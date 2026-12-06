# gaps.py <part>... — list every silence of 0.12 s or more left in a cut (<part>/vo-raw.wav), marked J when it sits on a join.
# A reviewer who wants "no pause between sentences" hears anything over ~0.15 s; run this on every cut before building.
# Also lists pieces shorter than 0.4 s: a scrap that short is usually the tail of a false start or a "cut" left between two
# reads. Listen to each one on its own.
import sys, json, subprocess, numpy as np
for k in sys.argv[1:]:
    x = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", f"{k}/vo-raw.wav", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True).stdout, np.float32)
    h = 160; db = 20 * np.log10(np.array([np.sqrt(np.mean(x[i:i + h] ** 2)) for i in range(0, len(x) - h, h)]) + 1e-9); thr = np.percentile(db, 95) - 30
    q = db < thr; gaps = []; i = 0
    while i < len(q):
        if q[i]:
            j = i
            while j < len(q) and q[j]: j += 1
            if (j - i) * 0.01 >= 0.12: gaps.append((i * 0.01, (j - i) * 0.01))
            i = j
        else: i += 1
    E = json.load(open(f"{k}/edl.json"))["segments"]; joins = [s["out_start"] for s in E[1:]]
    short = [f"piece {n} out {s['out_start']:.2f} ({s['out_end'] - s['out_start']:.2f} s, src {s['src_start']:.2f})" for n, s in enumerate(E) if s["out_end"] - s["out_start"] < 0.4]
    print(k, f"{len(x) / 16000:.1f}s,", len(gaps), "gaps >= 0.12 s:", ", ".join(f"{t:.2f}+{d:.2f}{'J' if min(abs(j - t - d / 2) for j in joins) < d / 2 + 0.1 else ''}" for t, d in gaps))
    if short: print(k, "SHORT PIECES, listen to each:", "; ".join(short))
