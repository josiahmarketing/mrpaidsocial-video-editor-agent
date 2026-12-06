# neighbours.py <part> <source voice wav> — for every EDL piece, hear the source just OUTSIDE it (0.7 s after its end, 0.7 s
# before its start) and measure how loud the piece's own first/last 40 ms are. A "cut" said right on the heels of a kept
# line leaks its first sound into the piece end (or its "t" into the next start) even though no word "cut" is inside.
import sys, json, subprocess, re, numpy as np
from faster_whisper import WhisperModel
k, wav = sys.argv[1], sys.argv[2]
m = WhisperModel("medium", device="cpu", compute_type="int8", cpu_threads=4); pad = np.zeros(6000, np.float32)
x = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", wav, "-ac", "1", "-ar", "16000", "-f", "s16le", "-"], capture_output=True).stdout, np.int16).astype(np.float32) / 32768
db = lambda a, b: 20 * np.log10(np.sqrt(np.mean(x[int(a * 16000):int(b * 16000)] ** 2)) + 1e-9)
def hear(a, b):
    r, _ = m.transcribe(np.concatenate([pad, x[int(max(a, 0) * 16000):int(b * 16000)], pad]), language="en", condition_on_previous_text=False)
    return " ".join(z.text.strip() for z in r)
for n, s in enumerate(json.load(open(f"{k}/edl.json"))["segments"]):
    a, b = s["src_start"], s["src_end"]
    after, before = hear(b, b + 0.7), hear(a - 0.7, a)
    flag = "CUT? " if re.search(r"\bcut", (after + " " + before).lower()) else "     "
    print(f"{flag}{k} {n:2d} src {a:7.2f}-{b:7.2f}  edge dB in {db(a, a + 0.04):4.0f}/{db(b - 0.04, b):4.0f}  before: {before[:40]:40s} after: {after[:40]}", flush=True)
