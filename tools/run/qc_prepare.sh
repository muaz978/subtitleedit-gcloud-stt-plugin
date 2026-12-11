#!/bin/zsh
# usage: qc_prepare.sh [--early] WORKDIR SRT_NAME CACHE_SLUG TOTAL_SECONDS
#   (the old form WORKDIR SRT_NAME RAW CACHE_SLUG TOTAL_SECONDS still works; RAW is then the name of the 16 kHz mono
#    s16le file for audio_check.py, default WORKDIR/raw)
# Default: waits for the first pass SRT, makes the two read cuts from its pauses, runs the cue scan, makes the audio file for
# audio_check.py, then sends read A and read B in ONE call (slow pieces get a second attempt in the other region by themselves).
# --early: the reads do not wait for the first pass. As soon as the tool has written its audio (a few seconds after it starts)
# and the first pass has started its chunks and is still alive 45 s later (run.log in WORKDIR), the read cuts are made from the
# silences of the AUDIO (make_spans_audio.py) and the reads are sent, beside the first pass; the cue scan and the audio file follow
# when the first pass SRT appears. A watchdog stops the reads if the first pass dies without leaving a subtitle (no money wasted).
# Start this right after you start the first pass, in the same folder where its output goes to run.log.
# Progress goes to WORKDIR/qc/progress.txt (one line per stage with the time); the last line of qc/reads_status.txt is "ready".
# TOTAL_SECONDS (episode length from ffprobe) is required: it is no longer defaulted.
EARLY=0
if [ "$1" = "--early" ]; then EARLY=1; shift; fi
if [ $# -eq 5 ]; then W="$1"; SRT="$2"; RAW="$3"; SLUG="$4"; D="$5"
elif [ $# -eq 4 ]; then W="$1"; SRT="$2"; RAW="raw"; SLUG="$3"; D="$4"
else
  echo "usage: qc_prepare.sh [--early] WORKDIR SRT_NAME CACHE_SLUG TOTAL_SECONDS" >&2; exit 2
fi
case "$D" in ''|*[!0-9.]*) echo "TOTAL_SECONDS must be a number, got '$D'" >&2; exit 2;; esac
Q="$(cd "$(dirname "$0")/../qc" && pwd)"  # tools/qc
CACHE="$HOME/.cache/se-stt/$SLUG"
cd "$W" || exit 2; mkdir -p qc build
P=qc/progress.txt
say() { echo "$(date +%H:%M:%S) $*" >> "$P"; }
: > qc/reads_status.txt
RPID=""
if [ $EARLY -eq 1 ]; then
  say "early mode: waiting for the tool's audio ($CACHE/audio.json)"
  until [ -s "$CACHE/audio.json" ] && [ -s "$CACHE/full.flac" ]; do sleep 3; done
  say "audio found"
  # do not pay for reads of a first pass that is not running: wait until the first pass has started its chunks
  # (run.log says "prefetching", at most 120 s), then until it is still alive 45 s later
  W0=$SECONDS
  until grep -q "prefetching" run.log 2>/dev/null || [ $((SECONDS - W0)) -ge ${QC_PREFETCH_WAIT:-120} ]; do sleep 3; done
  sleep ${QC_GATE_SECS:-45}
  if [ ! -s "$SRT" ] && ! pgrep -f "transcribe-episode.py" > /dev/null; then
    say "the first pass is not running and left no subtitle: reads NOT started (nothing spent). Look at run.log"
    echo "reads exit 3" >> qc/reads_status.txt; echo ready >> qc/reads_status.txt; exit 3
  fi
  say "first pass is running: starting the reads"
  python3 "$Q/make_spans_audio.py" "$CACHE/full.flac" "$D" A qc/spans_a.json > qc/spans.log 2>&1 || { say "make_spans_audio A FAILED, see qc/spans.log"; echo "reads exit 1" >> qc/reads_status.txt; echo ready >> qc/reads_status.txt; exit 1; }
  python3 "$Q/make_spans_audio.py" "$CACHE/full.flac" "$D" B qc/spans_b.json qc/spans_a.json >> qc/spans.log 2>&1 || { say "make_spans_audio B FAILED, see qc/spans.log"; echo "reads exit 1" >> qc/reads_status.txt; echo ready >> qc/reads_status.txt; exit 1; }
  say "spans made from the audio: $(head -1 qc/spans.log)"
  say "reads A and B started (one call, beside the first pass)"
  ( python3 "$Q/recheck.py" "$CACHE" qc/spans_a.json qc/fresh_a.json qc/spans_b.json qc/fresh_b.json > qc/recheck.log 2>&1
    RC=$?; echo "reads exit $RC" >> qc/reads_status.txt; say "reads finished (reads exit $RC)" ) &
  RPID=$!
  # watchdog: if the first pass dies and leaves no subtitle, stop the reads (they cost money)
  ( while kill -0 $RPID 2>/dev/null; do
      if [ ! -s "$SRT" ] && ! pgrep -f "transcribe-episode.py" > /dev/null; then
        sleep 30
        if [ ! -s "$SRT" ] && ! pgrep -f "transcribe-episode.py" > /dev/null && ! grep -q "reads exit" qc/reads_status.txt; then
          pkill -f "recheck.py $CACHE"; say "WATCHDOG: the first pass ended without a subtitle: reads stopped to save money. Look at run.log"; break
        fi
      fi
      sleep 15
    done ) &
fi
say "waiting for the first pass ($SRT)"
until [ -s "$SRT" ]; do sleep 20; done
say "first pass file found"
if [ $EARLY -eq 0 ]; then
  python3 "$Q/make_spans.py" "$SRT" "$D" A qc/spans_a.json > qc/spans.log 2>&1 || say "make_spans A FAILED, see qc/spans.log"
  python3 "$Q/make_spans.py" "$SRT" "$D" B qc/spans_b.json qc/spans_a.json >> qc/spans.log 2>&1 || say "make_spans B FAILED, see qc/spans.log"
  say "spans made"
fi
python3 "$Q/cues.py" "$SRT" > qc/cues_scan.txt 2>&1
say "cue scan done (qc/cues_scan.txt)"
FLAC="$CACHE/full.flac"
if [ -f "$FLAC" ] && [ ! -s "$RAW" ]; then
  ffmpeg -v error -y -i "$FLAC" -ac 1 -ar 16000 -f s16le "$RAW" && say "audio file for audio_check.py: $RAW" || say "ffmpeg for $RAW FAILED"
fi
if [ $EARLY -eq 0 ]; then
  say "reads A and B started (one call)"
  python3 "$Q/recheck.py" "$CACHE" qc/spans_a.json qc/fresh_a.json qc/spans_b.json qc/fresh_b.json > qc/recheck.log 2>&1
  RC=$?
  echo "reads exit $RC" >> qc/reads_status.txt
  say "reads finished (reads exit $RC)"
else
  wait $RPID        # the background subshell writes "reads exit N" and the progress line itself
fi
echo ready >> qc/reads_status.txt
