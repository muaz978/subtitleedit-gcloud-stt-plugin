# Helpers for a run and its checks

Small scripts used around a run of `transcribe-episode.py` and the fresh re-reads of section 5 of
[docs/episode-workflow.md](../../docs/episode-workflow.md). They find `tools/qc` and the episode tool by their
own path, so run them by their path from the episode's work folder, for example
`python3 tools/run/gaps.py episode.srt`. Keep the episode's own files in a folder of your own, never in the
repository. Most scripts print their usage when run with no arguments.

## Needs

- Python 3.9 or newer. `audio_check.py` also needs `numpy`; it tries another `python3` on the machine when the
  default one has none.
- `qc_prepare.sh` needs `zsh` and the same tools as `recheck.py` (see [tools/qc](../qc/README.md)).
- `net_check.py` and `qc_prepare.sh` are the only ones that talk to Google. `net_check.py` uploads and deletes a
  2 second silent file through the episode tool's own code, so it needs that tool's settings. It prints no
  project, bucket or account names.

## What each script does

| Script | What it does |
|:--|:--|
| `net_check.py` | Checks the connection before a long run (about a minute): endpoint round trips, machine load, and one upload and delete through the tool. Exit 0 GOOD, 1 SLOW, 2 BAD |
| `qc_prepare.sh` | Starts the two fresh reads for a run: makes the read cuts, runs the cue scan and the audio file for `audio_check.py`, and sends read A and read B in one call. `--early` sends the reads beside the first pass, cut from the silences of the audio |
| `gaps.py` | Gaps between cues of 12 seconds or more (or the length given) where both reads hear 3 or more words. Needs reads A and B; words within the edge margin of a piece are ignored |
| `missing_speech.py` | Speech that both reads hear at the same place and the subtitle lacks, as ready inserts to check by hand |
| `readsmatch.py` | Helpers that look words up in the fresh reads by absolute time, dropping words near a piece edge. Used by `missing_speech.py` |
| `audio_check.py` | Compares cue starts and ends with the speech onsets and offsets in a 16 kHz mono raw file, per 5 minute window, to find a block of cues shifted in time |
| `view.py` | A stretch of a subtitle beside the fresh reads, with words near a piece edge marked |
| `make_words.py` | Word timings for a delivered subtitle, taken from the fresh reads; words no read matched are spread evenly and marked `est` |

The edge margin is the same everywhere: 6 seconds for reads A and B, 2.5 seconds for C and D.
