# restarts.py <wav>... — hunt for a spoken "cut" or a restarted line left inside a finished cut. Transcribes the audio
# unprompted (medium; a script prompt makes the model "hear" the clean read) in overlapping 6 s windows, because a short
# false start is often swallowed when the model sees the whole sentence, then flags any "cut" and any 3+ word run that
# appears twice within 8 s (a script that repeats on purpose, "two to three weeks ... two to three times", is flagged too:
# read each hit in context). The utterance splitter can keep "false start, cut, clean read" in ONE utterance whose text
# shows only the clean read, so the plan looking right is no proof.
import sys, subprocess, re, numpy as np
from faster_whisper import WhisperModel
m = WhisperModel("medium", device="cpu", compute_type="int8", cpu_threads=4)
for f in sys.argv[1:]:
    x = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", f, "-ac", "1", "-ar", "16000", "-f", "s16le", "-"], capture_output=True).stdout, np.int16).astype(np.float32) / 32768
    dur, hits, words = len(x) / 16000, [], []
    for a in np.arange(0, max(dur - 1, 0.1), 3.0):
        s, _ = m.transcribe(x[int(a * 16000):int((a + 6) * 16000)], language="en", word_timestamps=True, condition_on_previous_text=False)
        ws = [(round(a + w.start, 2), re.sub(r"[^a-z0-9$']", "", w.word.lower())) for z in s for w in z.words]
        hits += [f"'cut' at {t:.2f}" for t, w in ws if w in ("cut", "cuts")]
        for i in range(len(ws) - 2):
            g = tuple(w for _, w in ws[i:i + 3])
            for j in range(i + 3, len(ws) - 2):
                if ws[j][0] - ws[i][0] > 8: break
                if ws[j][0] - ws[i][0] < 0.6: continue   # the same words seen again by the overlapping window
                if tuple(w for _, w in ws[j:j + 3]) == g: hits.append(f"repeat '{' '.join(g)}' at {ws[i][0]:.2f} and {ws[j][0]:.2f}")
    print(f, f"{dur:.1f}s:", "; ".join(sorted(set(hits))) or "no cut, no restart")
