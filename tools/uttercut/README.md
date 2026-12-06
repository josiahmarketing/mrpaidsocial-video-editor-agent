# uttercut — cut talking-head takes at the utterance level

For raw takes where the speaker reads off a script: pauses before lines, false starts,
restarts, and a spoken "cut" before a retake. Whole-take transcription merges a false
start into its retake and its word timestamps drift around stutters, so word-window
cutting both leaks restarts and clips sentence endings. Splitting the take into
utterances first makes every restart its own visible line.

| Script | What it does |
|---|---|
| `utter.py <take>...` | Split each take at pauses ≥ 0.30 s (RMS envelope, thresholds relative to the take's p90 level) and transcribe every utterance on its own (faster-whisper medium, word timestamps, a prompt that keeps "cut" / "um" in the text). Writes `utt/<take>.json`. |
| `cut.py <part>` | Build `<part>/mezz.mov` from the utterances listed in `plan.json` (or `$PLAN`), butted together. Each piece is tightened to the voice: the threshold sits above the room tone measured between utterances, with `LEAD` (0.07 s) before the first voiced frame and `TAIL` (0.13 s) after the last, so sentences finish and joins land about 0.2 s apart. Inner pauses longer than `MAXPAUSE` (0.32 s, 0 = keep) are shrunk the same way. Starts are floored and ends ceiled to the frame grid. Writes `<part>/edl.json`. `DRY=1` writes only the EDL. `SPEED=1.1` speeds the cut up: pictures are sampled 1.1× apart from the source (smooth when the source is 60 fps), the voice is time-stretched with pitch kept, and the EDL is written in sped-up time. Mirror the speaker with `hflip` in the plan's `vf`, so graphics added later stay readable. |
| `voiceclean.py <take> <out.wav>` | Clean the whole take's voice once, before cutting: noise profile from the room tone between utterances, gentle EQ, one soft compressor, static gain, limiter. Pass the result to `cut.py` with `AUDIO=<out.wav>`; the cutter then measures edges on the clean track and uses it as the cut's audio. |
| *(one-breath takes)* | A take with almost no gaps between utterances has no room tone to measure. `voiceclean.py` then profiles the quietest frames of the whole take, and `cut.py` uses the quietest 1 % as its floor, so quiet sentence endings are kept. |
| `gaze.py <video> <out.json>` | Per-frame blink and gaze scores, to find stretches where the speaker's eyes are on the script instead of the lens. |
| `tcheck.py <part>...` | Compare what the cut should say (source words inside each EDL piece) with a fresh transcript of the cut (`<part>/words.json`). Lists missing or added words with their output times. |
| `joinchk.py <part>` | Transcribe about 2.3 s across every join of the cut with a second model and print what is heard at each one. A `from` or `to` trim can leave a spoken "cut", half a word or a doubled word at the join that the utterance transcript does not show. |
| `vopolish.py <voice.wav> <words.json> <outdir>` | For a voice-over that was read fast and cut tight, with only 0.1-0.2 s between sentences and room tone audible between words. Inserts true silence at the quietest point of every sentence and comma boundary (0.24 / 0.40 after punchlines / 0.10 s), shifts the word times to match, then reduces room noise (profile from the read's own quiet frames), applies EQ, de-ess and light compression, and gates between words. Boundaries where speech runs through are left as read. The reviewer asked for "much cleaner, better pace". Check the result with an unprompted transcript diff. |
| `gaps.py <part>...` | List every silence of 0.12 s or more left in a cut, marked J on a join. For "no pause at all, cut from the last syllable into the next word" use `LEAD=0.02 TAIL=0.035 MAXPAUSE=0.10` and expect joins of 0.12-0.16 s at most; check the word count against the previous cut so a tighter TAIL did not clip a word ending. A lower count is not proof of a clip: diff the two transcripts word by word, and for each missing word print the source voice energy around the segment end (20 ms RMS). If the word's energy sits inside the kept segment, the transcriber merged it (a trailing "though" swallowed into the word before) and only the caption words need it put back. |
| `restarts.py <wav>...` | Last check before render: transcribes the finished cut UNPROMPTED (medium) in overlapping 6 s windows and flags every spoken "cut" and every 3-word run said twice within 8 s. Read each hit in context (a script can repeat on purpose). The utterance splitter can keep "false start, cut, clean read" in ONE utterance whose text shows only the clean read, so a plan that looks right proves nothing; one short shipped opening on "My client paid 280... cut." that way. Fix with `{"u":n,"start":<src s>}` at the restart's onset from the energy envelope. Caption transcripts: prompt with names, numbers and keywords only, never whole script sentences. A sentence prompt makes the model write the script's words where the speaker said something else ("your ads just because" for "your ads because"). Diff the caption words against an unprompted pass and re-hear each disagreement. |
| `shortscan.py <wav>...` + `neighbours.py <part> <source wav>` | The "cut" checks that count. restarts.py's 6 s windows MISSED two restarts the reviewer heard ("so how do you know of what, cut, so how do you know exactly" and a 0.2 s scrap between "so when you're" and "so when your price"): with a whole sentence around it the model smooths a 0.1-0.2 s "cut" away or hears it as "so"/"talk". shortscan.py transcribes the finished cut in 2 s windows every 0.75 s and flags cut-like words. Also treat any piece under ~0.4 s as suspect and listen to it alone: a scrap between a false start and its restart is a restart left in. neighbours.py hears the source just outside every piece and prints the piece's edge level, so a "cut" said on the heels of a kept line shows up with how much silence separates it (60 ms below -48 dB is clean). |
| `headchk.py <src> <t>...` | Transcribe 1.8 s from each start time. Use it to prove a piece's first word survives, or to find a clean edge by trying a few nearby times. |
| `pieces.py` | The cut's sound, built sample-exactly from the EDL (used by `cut.py`). Each piece is decoded on its own, padded or trimmed to exactly `frames x 1600` samples and joined in memory. Encoding sound next to the picture loses the last milliseconds of every piece, and the loss adds up join by join into a visible lip-sync drift. |
| `synccheck.py <part> <file>` | Find every piece's voice in a file (the cut's audio, the encoded voice track, or the FINISHED master) and print how far it sits from the piece's picture position; exit 1 beyond `TOL` ms (default 15). `--fix out.wav` rebuilds a drifted cut's audio exactly; `--remap words.json old-audio out.json` moves word times measured on the drifted audio onto the exact timeline. |

## Plan format

```json
{ "part": { "take": "take-03", "vf": "optional ffmpeg crop/scale", "keep": [
    0, 3,
    {"u": 17, "from": "and most of these"},
    {"u": 11, "to": "ask me"},
    {"u": 49, "start": 134.93},
    {"u": 127, "end": 360.97} ] } }
```

- `int`: the whole utterance.
- `from`: start at the last occurrence of that phrase in the utterance. This drops a restart.
- `to`: end after its first occurrence.
- `start` / `end`: absolute source seconds.

## Workflow

1. Run `utter.py` on every take, then `voiceclean.py` if the room is noisy or the voice will be compressed.
2. Read the utterance texts, then pick one clean reading of each script line:
   - Skip anything followed by a spoken "cut".
   - Skip a line that is read again later; take the later read.
3. Run `DRY=1 cut.py`, then `cut.py`. Scan the cut for silences over 0.2 s before going on: a loud room tone can pad every join.
4. Transcribe the cut and run `tcheck.py`.
5. Run `joinchk.py` and read every join. Then check every flagged head or tail with `headchk.py`. Transcribers drop or mishear fast,
   quiet words such as "you get", "it was… okay", or a trailing "so…".
   Read join 0 too (the cut's first piece): a false start and its spoken "cut" can sit INSIDE the first utterance
   when the pause before the retake is under the split threshold, and the utterance transcript (and a prompted
   transcript of the cut) then drop them. One delivered cut opened on "Pressure washing in, cut." that way. Find the
   retake from the energy envelope (speech, gap, a short burst for "cut", gap, speech) and start the piece there.
   Also end the last piece where the voice decays (about -45 dB), not later: speakers close their eyes or look away
   right after the last word, and the reviewer notices it.
6. Fix an edge with `start` / `end`, and re-cut.
7. For "immediate" cuts use `LEAD=0.04 TAIL=0.06 MAXPAUSE=0.2`, then run `gaze.py` on the cut. Glances at the end of a
   sentence go away with the tighter tail; glances at the start of a sentence cannot be cut without clipping the
   word, so cover the longer ones with a full-screen graphic or a transition.
