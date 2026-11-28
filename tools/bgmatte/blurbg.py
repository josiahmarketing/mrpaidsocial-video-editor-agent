# Background blur for talking-head video: MODNet alpha (512px), temporal EMA, blurred plate composited under the sharp person.
import sys, os, subprocess, numpy as np, cv2, onnxruntime as ort, time
inp, out = sys.argv[1], sys.argv[2]
ss, dur = (float(sys.argv[3]), float(sys.argv[4])) if len(sys.argv) > 4 else (None, None)
_probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", inp], capture_output=True, text=True).stdout.split(",")
# SIZE defaults to the input's own size. (It used to default to 1920x1080 with no scaling in the decoder: a 9:16 input was
# read as scrambled landscape frames and the run still "succeeded".) Set SIZE to scale; MW/MH default to the same shape.
W, H = map(int, os.environ.get("SIZE", f"{int(_probe[0])}x{int(_probe[1])}").split("x")); FPS = 30   # SIZE=1080x840 for a split-screen half
so = ort.SessionOptions(); so.intra_op_num_threads = 4
import os; sess = ort.InferenceSession(os.environ.get("MODNET", os.path.join(os.path.dirname(os.path.abspath(sys.argv[0])), "modnet.onnx")), so)
dec = ["ffmpeg", "-v", "error"] + (["-ss", str(ss), "-t", str(dur)] if ss is not None else []) + ["-i", inp, "-vf", f"fps={FPS},scale={W}:{H}", "-pix_fmt", "bgr24", "-f", "rawvideo", "-"]
enc = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
       "-c:v", "libx264", "-preset", "medium", "-crf", os.environ.get("CRF", "12"), "-g", os.environ.get("GOP", "1"), "-bf", "0", "-pix_fmt", "yuv420p", out]   # CRF=15 GOP=30 for a base that is only rendered from
p = subprocess.Popen(dec, stdout=subprocess.PIPE); q = subprocess.Popen(enc, stdin=subprocess.PIPE)
# BLUR: Gaussian sigma at quarter size (6 = heavy, the room unreadable; 2-2.5 = a soft lens blur where the room still
# reads). A reviewer asked for "not blur out the background too much, mainly focus on me" after the heavy default.
BLUR = float(os.environ.get("BLUR", "6"))
prev = None; n = 0; t0 = time.time()
mw, mh = int(os.environ.get("MW", 640 if W >= H else 352)), int(os.environ.get("MH", 352 if W >= H else 640))   # matte size, multiples of 32, same shape as the frame
big = None
while True:
    buf = p.stdout.read(W * H * 3)
    if len(buf) < W * H * 3: break
    f = np.frombuffer(buf, np.uint8).reshape(H, W, 3)
    if n % 2 == 0 or prev is None:
        x = cv2.resize(f, (mw, mh), interpolation=cv2.INTER_AREA)[:, :, ::-1].astype(np.float32) / 127.5 - 1
        a = sess.run(None, {"input": x.transpose(2, 0, 1)[None]})[0][0, 0]
        prev = a if prev is None else 0.6 * a + 0.4 * prev  # temporal smoothing
        al = cv2.resize(np.clip((prev - 0.08) / 0.84, 0, 1), (W, H), interpolation=cv2.INTER_LINEAR)
        al8 = cv2.merge([(al * 255).astype(np.uint8)] * 3)
    bg = cv2.GaussianBlur(cv2.resize(f, (W // 4, H // 4), interpolation=cv2.INTER_AREA), (0, 0), BLUR)
    bg = cv2.resize(bg, (W, H), interpolation=cv2.INTER_LINEAR)
    o = cv2.add(cv2.multiply(f, al8, scale=1 / 255), cv2.multiply(bg, cv2.bitwise_not(al8), scale=1 / 255))
    q.stdin.write(o.tobytes()); n += 1
q.stdin.close(); q.wait()
print(f"{n} frames {n/(time.time()-t0):.1f} fps", file=sys.stderr)
