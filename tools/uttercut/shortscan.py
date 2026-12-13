# shortscan.py <wav>... — transcribe a finished cut in short padded windows (2 s, every 0.75 s) and print every window, flagging
# cut-like words. A 0.1-0.2 s "cut" between a false start and the restart is smoothed away (or heard as "talk", "so") when
# the model sees a whole sentence; in a 2 s window it has nothing to lean on. Read the flagged windows by ear.
import sys, subprocess, re, numpy as np
from faster_whisper import WhisperModel
m = WhisperModel("medium", device="cpu", compute_type="int8", cpu_threads=4)
LIKE = re.compile(r"^(cut|cuts|cup|cot|kat|cat|kut|caught|cud|kit|gut|cuz|talk|top|tuck|cuff|court|coat|card|redo|redid|retake)$")  # restart words: speakers also say "redo that part"
for f in sys.argv[1:]:
    x = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", f, "-ac", "1", "-ar", "16000", "-f", "s16le", "-"], capture_output=True).stdout, np.int16).astype(np.float32) / 32768
    pad = np.zeros(4000, np.float32); n = 0
    for a in np.arange(0, len(x) / 16000 - 0.5, 0.75):
        r, _ = m.transcribe(np.concatenate([pad, x[int(a * 16000):int((a + 2) * 16000)], pad]), language="en", word_timestamps=True, condition_on_previous_text=False, beam_size=5)
        ws = [(a + w.start - 0.25, re.sub(r"[^a-z0-9$']", "", w.word.lower())) for z in r for w in z.words]
        hit = any(LIKE.match(w) for _, w in ws); n += hit
        print(("HIT " if hit else "    ") + f"{f} {a:6.2f}: " + " ".join(f"{w}@{t:.2f}" for t, w in ws), flush=True)
    print(f"== {f}: {n} window(s) with a cut-like word")
