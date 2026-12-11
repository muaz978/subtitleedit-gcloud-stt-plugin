"""Check the connection to Google before a long run (about 1 minute). Prints no project, bucket or account names.

usage: python3 "$SCR/net_check.py"          exit 0 = GOOD, 1 = SLOW (start, but expect a slow day), 2 = BAD (do not start)

1. HTTPS round trips to the speech and storage endpoints (3 tries each)
2. machine load and the biggest CPU users (a loaded Mac made gcloud uploads stall in one run)
3. a real round trip through the tool's own code: upload a 2 s silent flac to the bucket, then delete it
Thresholds: an endpoint answering slower than 3 s, or an upload slower than 20 s, is SLOW; no answer or an error is BAD.
"""
import importlib.util, os, subprocess, sys, tempfile, time

SC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")  # the tools folder
TOOL = os.path.join(SC, "transcribe-episode.py")
status = 0


def worse(level):
    global status
    status = max(status, level)


print("1. endpoints (curl, 3 tries each; any HTTP answer counts, the time is what matters)")
for host in ("us-speech.googleapis.com", "eu-speech.googleapis.com", "storage.googleapis.com"):
    times = []
    for _ in range(3):
        p = subprocess.run(["curl", "-s", "-o", "/dev/null", "-m", "15", "-w", "%{http_code} %{time_total}", f"https://{host}/"],
                           capture_output=True, text=True)
        try:
            code, t = p.stdout.split()
            times.append(float(t) if code != "000" else None)
        except ValueError:
            times.append(None)
    ok = [t for t in times if t is not None]
    if not ok:
        print(f"   {host}: NO ANSWER in 3 tries -> BAD")
        worse(2)
    else:
        slow = max(ok) > 3.0 or len(ok) < 3
        print(f"   {host}: {', '.join('%.2fs' % t if t is not None else 'timeout' for t in times)}" + (" -> SLOW" if slow else ""))
        if slow:
            worse(1)

print("2. machine load")
load = os.getloadavg()
print("   load average %.1f %.1f %.1f" % load)
rows = []
for line in subprocess.run(["ps", "-Ao", "pcpu,comm"], capture_output=True, text=True).stdout.splitlines()[1:]:
    pc, _, name = line.strip().partition(" ")
    try:
        rows.append((float(pc), os.path.basename(name.strip())[:60]))
    except ValueError:
        pass
for pc, name in sorted(rows, reverse=True)[:4]:
    print("   %5.1f%%  %s" % (pc, name))
if load[0] > 12:
    print("   -> SLOW (high load: close heavy apps before a long run)")
    worse(1)

print("3. upload and delete through the tool's own code")
try:
    spec = importlib.util.spec_from_file_location("te", TOOL)
    te = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(te)
    te.load_config()
    work = tempfile.mkdtemp()
    ep = te.Episode(os.path.join(work, "v.mp4"), os.path.join(work, "o.srt"), work)
    os.makedirs(ep.raw, exist_ok=True)
    clip = os.path.join(work, "net-check.flac")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=16000:cl=mono", "-t", "2", "-sample_fmt", "s16", clip], check=True)
    t0 = time.time()
    uri = ep.upload(clip, "net-check")
    up = time.time() - t0
    t1 = time.time()
    proc = ep.run_proc([ep.deploy()[2], "storage", "rm", "-q", *ep.account, uri])
    rm = time.time() - t1
    print("   upload %.1fs, delete %.1fs (%s)" % (up, rm, "ok" if proc.returncode == 0 else "DELETE FAILED"))
    if proc.returncode != 0:
        worse(1)
    if up > 20 or rm > 20:
        print("   -> SLOW")
        worse(1)
except SystemExit as e:
    print("   FAILED:", str(e)[:200])
    worse(2)
except Exception as e:
    print("   FAILED:", type(e).__name__, str(e)[:200])
    worse(2)

print({0: "RESULT: GOOD, start the run", 1: "RESULT: SLOW, you can start but expect a slow Google; do not poll while waiting",
       2: "RESULT: BAD, do not start; fix the connection first (Wi-Fi, VPN, DNS) and run this again"}[status])
sys.exit(status)
