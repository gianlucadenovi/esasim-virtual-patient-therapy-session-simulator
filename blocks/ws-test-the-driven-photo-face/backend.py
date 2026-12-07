# ── EsaSim block ──────────────────────────────────────────────────────
# Test the driven photo face (ws-test-the-driven-photo-face) · version 1 · worker block, Python: def run(ctx)
# A photo face with our own motion on top of Ditto/LivePortrait: blinks, gaze, brows and mouth from the emotion, head drift and nods; four emotions and listening
# Workspace: Gianluca De Novi's workspace · Author: Gianluca De Novi
# Saved: 2026-12-06
#
# Inputs   ctx.inputs["id"] is a list of files: .path .name .size .read_text() .read_json()
#   photos      Files (png, jpg, jpeg, webp) Photos
# Outputs  ctx.output("id", "name.ext") is the path to write; ctx.write_json / ctx.write_text
#   videos      Files (mp4, jpg)          Videos and sheets
#   speed       Items (json)              Speed
#   telemetry   Live telemetry            ctx.telemetry("channel", data) while it runs
# Settings ctx.params["key"]
#   photos      text      Photos (names) = "giulia"
#   voice       text      Voice (Kokoro) = "af_heart"
#   motion      number    Head motion (x) = 1.3
# Runs on  NVIDIA GPU. Return a dict to fill the "result" output.
# Packages torch[cuda], librosa, onnxruntime-gpu>=1.20,<1.24, imageio, imageio-ffmpeg, opencv-python, scikit-image, scipy, einops, filetype, tqdm, kokoro>=0.9.4, misaki[en]>=0.9.4, huggingface_hub>=0.26,<1.0, soundfile, numpy (installed by the worker with pip when missing)
# EsaSim rewrites these lines from the block's definition each time it is saved: change the definition, not them.
# ── end of EsaSim block header ────────────────────────────────────────

"""Test a photo face driven by our own motion: Ditto (Ant Group, Apache-2.0) draws the face with LivePortrait and moves
the lips from the voice; on top of that this block sets, frame by frame, what a real patient's face does: blinks, eye
movements (looking away, down), brows and mouth corners from the emotion, head tilts and nods, and stillness or
fidgeting. One photo speaks four lines with four emotions, then listens. Writes driven-<photo>.mp4 (with the sound),
a contact sheet per emotion and speed.json. Any OS: PyTorch, ONNX Runtime, no MediaPipe or Cython."""
import io
import json
import math
import os
import random
import shutil
import subprocess
import sys
import time
import urllib.request
import zipfile

REPO = "digital-avatar/ditto-talkinghead"
CODE_ZIP = "https://codeload.github.com/antgroup/ditto-talkinghead/zip/refs/heads/main"
FPS = 25
# (emotion, what the patient says, voice); each line is followed by a short pause
SCRIPT = [
    ("neutral", "Hi. Yes, I found the place all right, thanks. I'm a bit early, actually."),
    ("sad", "Since I lost the job, I just don't see the point anymore. Some mornings I can't even get up."),
    ("anxious", "And then my heart starts racing, and I think, what if it happens again on the train? What if I can't breathe?"),
    ("angry", "Honestly, I don't know why I'm here. My boss sent me. I'm not the one with the problem."),
]
LISTEN_S = 5.0                                   # then the patient listens in silence

# How each emotion sits on the face, in the units of the AdvancedLivePortrait controls (MIT): eyes (+ open, - closed),
# eyebrow (+ raised, - knitted), smile (+ up, - corners down), and the head (degrees), plus how the eyes behave.
EMOTION = {
    "neutral": {"eyes": 0, "eyebrow": 0, "smile": 0.05, "pitch": 0, "yaw": 0, "roll": 0,
                "gaze_away": 0.15, "gaze_down": 0.0, "blink_s": 3.5, "sway": 1.0},
    "sad": {"eyes": -5, "eyebrow": 4, "frown": 5, "smile": -0.35, "pitch": 5, "yaw": 0, "roll": 2,
            "gaze_away": 0.35, "gaze_down": 0.7, "blink_s": 4.5, "sway": 0.6},
    "anxious": {"eyes": 4, "eyebrow": 9, "frown": 3, "smile": -0.15, "pitch": -1, "yaw": 0, "roll": 0,
                "gaze_away": 0.55, "gaze_down": 0.2, "blink_s": 2.0, "sway": 1.6},
    "angry": {"eyes": -3, "eyebrow": -9, "smile": -0.25, "pitch": -3, "yaw": 0, "roll": 0,
              "gaze_away": 0.05, "gaze_down": 0.0, "blink_s": 5.5, "sway": 0.8},
}


def data_dir():
    base = os.environ.get("ESASIM_DATA_DIR")
    if not base:
        here = os.path.abspath(os.getcwd())
        jobs = os.path.dirname(os.path.dirname(here))
        base = os.path.dirname(jobs) if os.path.basename(jobs) == "jobs" else here
    if "onedrive" in base.lower():
        base = os.path.join(os.path.expanduser("~"), ".cache", "esasim")
    d = os.path.join(base, "cache", "ditto")
    os.makedirs(d, exist_ok=True)
    os.environ.setdefault("HF_HOME", os.path.join(base, "cache", "huggingface"))
    os.environ["HF_HUB_DISABLE_XET"] = "1"
    return d


def get_code(d, log):
    root = os.path.join(d, "code")
    if not os.path.isfile(os.path.join(root, ".ready")):
        log("Ditto: getting the code (GitHub)")
        raw = urllib.request.urlopen(CODE_ZIP, timeout=120).read()
        shutil.rmtree(root, ignore_errors=True)
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            top = z.namelist()[0].split("/")[0]
            z.extractall(d)
        os.replace(os.path.join(d, top), root)
        open(os.path.join(root, ".ready"), "w").write("ok")
    # the Cython blend -> NumPy; MediaPipe only when asked for (its wheels need AES-NI)
    with open(os.path.join(root, "core", "utils", "blend", "__init__.py"), "w") as f:
        f.write("import numpy as np\n\n\ndef blend_images_cy(mask_warped, frame_warped, frame_rgb, result):\n"
                "    m = mask_warped[..., None]\n"
                "    np.copyto(result, np.clip(m * frame_warped + (1.0 - m) * frame_rgb, 0, 255).astype(np.uint8))\n")
    p = os.path.join(root, "core", "aux_models", "modules", "__init__.py")
    s = open(p).read()
    if "from .landmark478 import Landmark478\n" in s:
        s = s.replace("from .landmark478 import Landmark478\n", "\n\ndef Landmark478(*a, **k):\n    from .landmark478 import Landmark478 as _L\n    return _L(*a, **k)\n\n\n")
        open(p, "w").write(s)
    return root


# ---------------------------------------------------------------------------------------------- the motion director
def face_offsets(np, eyes=0.0, eyebrow=0.0, frown=0.0, smile=0.0, pupil_x=0.0, pupil_y=0.0):
    """LivePortrait expression offsets (21 keypoints x 3) for these controls, after AdvancedLivePortrait's calc_fe."""
    e = np.zeros((21, 3), np.float32)
    e[20, 1] += smile * -0.01; e[14, 1] += smile * -0.02; e[17, 1] += smile * 0.0065; e[17, 2] += smile * 0.003
    e[13, 1] += smile * -0.00275; e[16, 1] += smile * -0.00275; e[3, 1] += smile * -0.0035; e[7, 1] += smile * -0.0035
    if pupil_x > 0:
        e[11, 0] += pupil_x * 0.0007; e[15, 0] += pupil_x * 0.001
    else:
        e[11, 0] += pupil_x * 0.001; e[15, 0] += pupil_x * 0.0007
    e[11, 1] += pupil_y * -0.001; e[15, 1] += pupil_y * -0.001
    eyes = eyes - pupil_y / 2.0
    e[11, 1] += eyes * -0.001; e[13, 1] += eyes * 0.0003; e[15, 1] += eyes * -0.001; e[16, 1] += eyes * 0.0003
    e[1, 1] += eyes * -0.00025; e[2, 1] += eyes * 0.00025
    if eyebrow > 0:
        e[1, 1] += eyebrow * 0.001; e[2, 1] += eyebrow * -0.001
    else:
        e[1, 0] += eyebrow * -0.001; e[2, 0] += eyebrow * 0.001; e[1, 1] += eyebrow * 0.0003; e[2, 1] += eyebrow * -0.0003
    if frown:                                             # inner brows together (worry), on top of the raise
        e[1, 0] += frown * 0.0006; e[2, 0] += frown * -0.0006
    return e.reshape(1, -1)


class Director:
    """Frame-by-frame face of a person on a video call: the emotion eases in over half a second, blinks come at
    random (often after a shift of gaze), the eyes look away and come back, the head drifts and nods."""

    def __init__(self, np, seed=7):
        self.np, self.r = np, random.Random(seed)
        self.cur = dict(EMOTION["neutral"])
        self.gx = self.gy = 0.0              # where the eyes look now
        self.tx = self.ty = 0.0              # where they are going
        self.next_gaze = 1.0
        self.next_blink = 1.5
        self.blink_t = -1.0
        self.phase = [self.r.random() * 6.28 for _ in range(6)]

    def frame(self, t, emotion, speaking, nod=0.0):
        np, r = self.np, self.r
        want = EMOTION[emotion]
        k = 1 - math.exp(-1.0 / (0.5 * FPS))                 # ease toward the emotion (time constant 0.5 s)
        for key in ("eyes", "eyebrow", "frown", "smile", "pitch", "yaw", "roll", "sway"):
            self.cur[key] = self.cur.get(key, 0) + (want.get(key, 0) - self.cur.get(key, 0)) * k
        # eyes: hold a point, then jump (a saccade) somewhere else; away more when sad or anxious, down when sad
        if t >= self.next_gaze:
            if r.random() < want["gaze_away"] + (0.0 if speaking else 0.1):
                if r.random() < want["gaze_down"]:
                    self.tx, self.ty = r.uniform(-4, 4), r.uniform(-9, -5)
                else:
                    self.tx, self.ty = r.choice([-1, 1]) * r.uniform(6, 11), r.uniform(-3, 3)
                hold = r.uniform(0.6, 1.6)
            else:
                self.tx, self.ty = r.uniform(-1.5, 1.5), r.uniform(-1, 1)      # back to the listener
                hold = r.uniform(1.2, 3.5)
            self.next_gaze = t + hold
            if r.random() < 0.35 and self.blink_t < 0:                       # a blink often goes with a shift
                self.blink_t = t
        a = 0.55                                                             # a saccade takes 2-3 frames
        self.gx += (self.tx - self.gx) * a
        self.gy += (self.ty - self.gy) * a
        # blinks: 0.2 s, closing faster than opening
        if self.blink_t < 0 and t >= self.next_blink:
            self.blink_t = t
        close = 0.0
        if self.blink_t >= 0:
            u = (t - self.blink_t) / 0.2
            if u >= 1:
                self.blink_t = -1.0
                self.next_blink = t + max(0.8, r.expovariate(1.0 / want["blink_s"]))
            else:
                close = math.sin(math.pi * min(1.0, u * 1.3)) if u < 0.77 else (1 - u) / 0.23
        eyes = self.cur["eyes"] - 18.0 * close
        # head: slow drift (more when anxious), a nod when asked, a little more movement while speaking
        sw = self.cur["sway"] * (1.3 if speaking else 1.0)
        p = self.phase
        pitch = self.cur["pitch"] + sw * (1.2 * math.sin(t * 0.7 + p[0]) + 0.6 * math.sin(t * 1.9 + p[1])) + nod
        yaw = self.cur["yaw"] + sw * (1.8 * math.sin(t * 0.43 + p[2]) + 0.5 * math.sin(t * 1.3 + p[3])) + 0.25 * self.gx
        roll = self.cur["roll"] + sw * (0.9 * math.sin(t * 0.37 + p[4]) + 0.3 * math.sin(t * 1.1 + p[5]))
        exp = face_offsets(np, eyes=eyes, eyebrow=self.cur["eyebrow"], frown=self.cur.get("frown", 0),
                           smile=self.cur["smile"], pupil_x=self.gx, pupil_y=self.gy)
        return {"delta_exp": exp, "delta_pitch": pitch + 2.0, "delta_yaw": yaw, "delta_roll": roll}


# ---------------------------------------------------------------------------------------------- the test
def run(ctx):
    import importlib
    import numpy as np
    import torch
    log = ctx.log
    d = data_dir()
    log("Device: %s" % (torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU (no CUDA)"))
    root = get_code(d, log)
    try:
        ort = importlib.import_module("onnxruntime")
        if hasattr(ort, "preload_dlls"):
            ort.preload_dlls()
    except Exception as e:  # noqa: BLE001
        log("onnxruntime: %s" % e)
    from huggingface_hub import snapshot_download, list_repo_files, hf_hub_download
    wroot = snapshot_download(REPO, allow_patterns=["ditto_cfg/*", "ditto_pytorch/**"])
    files = list_repo_files(REPO)
    sys.path.insert(0, root)
    cfg_pkl = os.path.join(wroot, "ditto_cfg", "v0.4_hubert_cfg_pytorch.pkl")
    data_root = os.path.join(wroot, "ditto_pytorch")
    lm = {}
    for key, part in (("blaze_face_model_path", "blaze_face"), ("face_mesh_model_path", "face_mesh")):
        hit = [f for f in files if f.startswith("ditto_onnx/") and part in os.path.basename(f) and f.endswith(".onnx")]
        if hit:
            lm[key] = hf_hub_download(REPO, hit[0])
    replace = {"base_cfg": {"landmark478_cfg": dict(lm, device="cuda", force_ori_type=False, task_path="")}} if len(lm) == 2 else {}

    # the voice: each line with its emotion, then silence for listening
    from kokoro import KPipeline
    import librosa
    import soundfile as sf
    voice = str(ctx.params.get("voice") or "af_heart")
    tts = KPipeline(lang_code="a")
    parts, marks, t = [], [], 0.0
    for emo, line in SCRIPT:
        a = np.concatenate([np.asarray(x, np.float32) for _, _, x in tts(line, voice=voice, speed=0.95)])
        a = librosa.resample(a, orig_sr=24000, target_sr=16000).astype(np.float32)
        gap = np.zeros(int(0.7 * 16000), np.float32)
        marks.append((t, t + len(a) / 16000.0, emo, True))
        marks.append((t + len(a) / 16000.0, t + (len(a) + len(gap)) / 16000.0, emo, False))
        parts += [a, gap]
        t += (len(a) + len(gap)) / 16000.0
    parts.append(np.zeros(int(LISTEN_S * 16000), np.float32))
    marks.append((t, t + LISTEN_S, "neutral", False))
    a16 = np.concatenate(parts)
    secs = len(a16) / 16000.0
    wav = os.path.join(d, "driven.wav")
    sf.write(wav, a16, 16000)
    log("Speech: %.1f s in %d parts" % (secs, len(marks)))

    def at(tt):
        for s0, s1, emo, spk in marks:
            if s0 <= tt < s1:
                return emo, spk
        return "neutral", False

    spo = importlib.import_module("stream_pipeline_online")
    times = []

    class Timed(spo.VideoWriterByImageIO):
        def __call__(self, img, fmt="bgr"):
            times.append(time.time())
            super().__call__(img, fmt)

    spo.VideoWriterByImageIO = Timed
    t0 = time.time()
    SDK = spo.StreamSDK(cfg_pkl, data_root, **replace)
    log("Ditto: networks ready in %.1f s" % (time.time() - t0))
    ff = importlib.import_module("imageio_ffmpeg").get_ffmpeg_exe()

    try:
        photos = sorted(list(ctx.inputs["photos"] or []), key=lambda f: f.name)
    except Exception:  # noqa: BLE001
        photos = []
    want = [s.strip().lower() for s in str(ctx.params.get("photos") or "giulia").split(",") if s.strip()]
    photos = [f for f in photos if os.path.splitext(os.path.basename(f.name))[0].lower() in want] or photos[:1]
    report = {"device": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "cpu", "seconds": secs, "runs": []}
    amp = float(ctx.params.get("motion") or 1.3)
    for f in photos:
        name = os.path.splitext(os.path.basename(f.name))[0]
        n = int(math.ceil(secs * FPS))
        director = Director(np)
        ctrl = {}
        nods = {}
        for s0, s1, emo, spk in marks:                   # while listening: two slow nods
            if not spk and s1 - s0 > 2:
                for c in (s0 + 1.0, s0 + 3.0):
                    for j in range(int(0.8 * FPS)):
                        nods[int(c * FPS) + j] = 3.0 * math.sin(math.pi * j / (0.8 * FPS))
        for i in range(n):
            tt = i / float(FPS)
            emo, spk = at(tt)
            ctrl[i] = director.frame(tt, emo, spk, nod=nods.get(i, 0.0))
        del times[:]
        kw = {"online_mode": True, "use_d_keys": {"exp": 1.0, "pitch": amp, "yaw": amp, "roll": amp, "t": 1.0}}
        tag = "driven-%s" % name
        tmp = os.path.join(d, "out-%s.mp4" % tag)
        t0 = time.time()
        SDK.setup(f.path, tmp, **kw)
        SDK.setup_Nd(N_d=n, fade_in=-1, fade_out=-1, ctrl_info=ctrl)
        chunk = (3, 5, 2)
        audio = np.concatenate([np.zeros((chunk[0] * 640,), np.float32), a16], 0)
        split = int(sum(chunk) * 0.04 * 16000) + 80
        t_feed = time.time()
        for i0 in range(0, len(audio), chunk[1] * 640):
            c = audio[i0:i0 + split]
            if len(c) < split:
                c = np.pad(c, (0, split - len(c)))
            SDK.run_chunk(c, chunk)
        SDK.close()
        got = len(times)
        fps = (got - 1) / max(1e-3, times[-1] - times[0]) if got > 1 else 0.0
        r = {"photo": name, "frames": got, "fps": round(fps, 1), "first_frame_s": round(times[0] - t_feed, 2) if times else None,
             "total_s": round(time.time() - t_feed, 2), "seconds": round(secs, 1)}
        report["runs"].append(r)
        log("%s: %s" % (tag, json.dumps(r)))
        mp4 = ctx.output("videos", "%s.mp4" % tag)
        p = subprocess.run([ff, "-loglevel", "error", "-y", "-i", SDK.tmp_output_path, "-i", wav, "-map", "0:v", "-map", "1:a",
                            "-c:v", "copy", "-c:a", "aac", "-shortest", mp4], capture_output=True, text=True)
        if p.returncode:
            log("ffmpeg: %s" % p.stderr[-500:])
        # a contact sheet per emotion: four moments of each line, and the listening
        import cv2
        cap = cv2.VideoCapture(SDK.tmp_output_path)
        rows = []
        for s0, s1, emo, spk in marks:
            if not spk and s1 - s0 < 2:
                continue
            pics = []
            for j in range(5):
                cap.set(cv2.CAP_PROP_POS_FRAMES, int((s0 + (s1 - s0) * (j + 0.5) / 5) * FPS))
                ok, fr = cap.read()
                if ok:
                    h = 300
                    pics.append(cv2.resize(fr, (int(fr.shape[1] * h / fr.shape[0]), h)))
            if pics:
                row = np.hstack(pics)
                cv2.putText(row, emo + (" (speaking)" if spk else " (listening)"), (10, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
                rows.append(row)
        cap.release()
        if rows:
            w = min(x.shape[1] for x in rows)
            cv2.imwrite(ctx.output("videos", "sheet-%s.jpg" % tag), np.vstack([x[:, :w] for x in rows]), [cv2.IMWRITE_JPEG_QUALITY, 85])
        ctx.progress(90, tag)
    ctx.write_json("speed", "speed.json", report)
    ctx.progress(100, "done")
    return {"runs": len(report["runs"])}
