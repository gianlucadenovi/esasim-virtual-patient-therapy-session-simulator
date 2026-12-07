# ── EsaSim block ──────────────────────────────────────────────────────
# Test Ditto talking heads (ws-test-ditto-talking-heads) · version 6 · worker block, Python: def run(ctx)
# Tests Ditto (whole-face talking head from one photo, PyTorch, any OS) on this worker: quality videos and real-time speed
# Workspace: Gianluca De Novi's workspace · Author: Gianluca De Novi
# Saved: 2026-12-06
#
# Inputs   ctx.inputs["id"] is a list of files: .path .name .size .read_text() .read_json()
#   photos      Files (png, jpg, jpeg, webp) Photos
# Outputs  ctx.output("id", "name.ext") is the path to write; ctx.write_json / ctx.write_text
#   videos      Files (mp4)               Videos
#   speed       Items (json)              Speed
#   telemetry   Live telemetry            ctx.telemetry("channel", data) while it runs
# Settings ctx.params["key"]
#   max_photos  number    Photos to test = 2
# Runs on  NVIDIA GPU. Return a dict to fill the "result" output.
# Packages torch[cuda], librosa, onnxruntime-gpu>=1.20,<1.24, imageio, imageio-ffmpeg, opencv-python, scikit-image, scipy, einops, filetype, tqdm, kokoro>=0.9.4, misaki[en]>=0.9.4, huggingface_hub>=0.26,<1.0, soundfile, numpy (installed by the worker with pip when missing)
# EsaSim rewrites these lines from the block's definition each time it is saved: change the definition, not them.
# ── end of EsaSim block header ────────────────────────────────────────

"""Test Ditto (Ant Group, Apache-2.0) in plain PyTorch on this worker: does a photo talk with its whole face, in real
time, on Windows and Linux alike? For each photo: a spoken sentence (Kokoro), streamed to Ditto in 200 ms chunks like
a live call, at full speed (how many frames a second this GPU makes) and at the speed of speech (how far behind it
falls). Writes talk-<name>[-emo].mp4 (with the sound) and speed.json."""
import io
import json
import os
import shutil
import sys
import time
import urllib.request
import zipfile

REPO = "digital-avatar/ditto-talkinghead"
CODE_ZIP = "https://codeload.github.com/antgroup/ditto-talkinghead/zip/refs/heads/main"
SENTENCE = ("Honestly, I don't really know why I'm here. My wife thought it would help, but I've been "
            "sleeping badly for months, and some days I just can't get out of bed.")
EMO = {"neutral": 4, "emo0": 0, "emo5": 5}   # Ditto has 8 emotion classes; 4 is its default (the labels are not published)


def data_dir():
    base = os.environ.get("ESASIM_DATA_DIR")              # the worker's data folder (a home folder can be small)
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
    if os.path.isfile(os.path.join(root, ".ready")):
        return root
    log("Ditto: getting the code (GitHub)")
    raw = urllib.request.urlopen(CODE_ZIP, timeout=120).read()
    shutil.rmtree(root, ignore_errors=True)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        top = z.namelist()[0].split("/")[0]
        z.extractall(d)
    os.replace(os.path.join(d, top), root)
    # the Cython blend (needs a C compiler at run time) -> the same arithmetic in NumPy, on every OS
    with open(os.path.join(root, "core", "utils", "blend", "__init__.py"), "w") as f:
        f.write("import numpy as np\n\n\ndef blend_images_cy(mask_warped, frame_warped, frame_rgb, result):\n"
                "    m = mask_warped[..., None]\n"
                "    np.copyto(result, np.clip(m * frame_warped + (1.0 - m) * frame_rgb, 0, 255).astype(np.uint8))\n")
    open(os.path.join(root, ".ready"), "w").write("ok")
    return root


def patch_code(root):
    """MediaPipe only when asked for (its wheels need AES-NI and crash on processors without it)."""
    p = os.path.join(root, "core", "aux_models", "modules", "__init__.py")
    s = open(p).read()
    if "from .landmark478 import Landmark478\n" in s:
        s = s.replace("from .landmark478 import Landmark478\n", "\n\ndef Landmark478(*a, **k):\n    from .landmark478 import Landmark478 as _L\n    return _L(*a, **k)\n\n\n")
        open(p, "w").write(s)


def get_weights(log):
    from huggingface_hub import snapshot_download, list_repo_files
    t = time.time()
    log("Ditto: getting the weights (PyTorch, once per worker)")
    path = snapshot_download(REPO, allow_patterns=["ditto_cfg/*", "ditto_pytorch/**"])
    log("Ditto: weights on disk (%.0f s)" % (time.time() - t))
    return path, list_repo_files(REPO)


def run(ctx):
    import numpy as np
    import torch
    log = ctx.log
    d = data_dir()
    log("Device: %s" % (torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU (no CUDA)"))
    root = get_code(d, log)
    patch_code(root)
    try:
        import onnxruntime as ort
        if hasattr(ort, "preload_dlls"):
            ort.preload_dlls()                 # CUDA and cuDNN from torch's own wheels
        log("onnxruntime %s: %s" % (ort.__version__, ort.get_available_providers()))
    except Exception as e:  # noqa: BLE001
        log("onnxruntime: %s" % e)
    wroot, files = get_weights(log)
    sys.path.insert(0, root)

    import pickle
    cfg_pkl = os.path.join(wroot, "ditto_cfg", "v0.4_hubert_cfg_pytorch.pkl")
    data_root = os.path.join(wroot, "ditto_pytorch")
    cfg = pickle.load(open(cfg_pkl, "rb"))
    # whatever the config names that is not in ditto_pytorch: fetch it from the repo by its name
    from huggingface_hub import hf_hub_download
    want = []
    for k, v in cfg["base_cfg"].items():
        for kk in ("model_path", "task_path", "blaze_face_model_path", "face_mesh_model_path"):
            if isinstance(v, dict) and v.get(kk):
                want.append(v[kk])
    want.append(cfg["audio2motion_cfg"]["model_path"])
    for w2 in (cfg.get("wav2feat_cfg") or {}).values() if isinstance(cfg.get("wav2feat_cfg"), dict) else []:
        if isinstance(w2, dict) and w2.get("model_path"):
            want.append(w2["model_path"])
    for p in want:
        if not os.path.exists(os.path.join(data_root, p)):
            hit = [f for f in files if f.endswith("/" + os.path.basename(p)) and "trt" not in f]
            log("Ditto: %s is not in ditto_pytorch; fetching %s" % (p, hit[:1]))
            if hit:
                src = hf_hub_download(REPO, hit[0])
                dst = os.path.join(data_root, p)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copyfile(src, dst)
    # eye landmarks: Ditto's ONNX BlazeFace + FaceMesh instead of the MediaPipe task
    lm = {}
    for key, part in (("blaze_face_model_path", "blaze_face"), ("face_mesh_model_path", "face_mesh")):
        hit = [f for f in files if f.startswith("ditto_onnx/") and part in os.path.basename(f) and f.endswith(".onnx")]
        if hit:
            lm[key] = hf_hub_download(REPO, hit[0])
    log("Ditto: landmark478 was %s; now %s" % (json.dumps(cfg["base_cfg"].get("landmark478_cfg"))[:300], lm))
    replace = {}
    if len(lm) == 2:
        replace = {"base_cfg": {"landmark478_cfg": dict(lm, device="cuda", force_ori_type=False, task_path="")}}
    log("Ditto config: %s" % json.dumps({k: (v.get("model_path") if isinstance(v, dict) else None) for k, v in cfg["base_cfg"].items()}))
    log("Ditto defaults: %s" % json.dumps({k: str(v)[:60] for k, v in cfg.get("default_kwargs", {}).items()}))

    # the voice
    from kokoro import KPipeline
    tts = KPipeline(lang_code="a")
    speech = np.concatenate([np.asarray(a, np.float32) for _, _, a in tts(SENTENCE, voice="am_michael")])
    import librosa
    a16 = librosa.resample(speech, orig_sr=24000, target_sr=16000).astype(np.float32)
    secs = len(a16) / 16000.0
    import soundfile as sf
    wav = os.path.join(d, "speech.wav")
    sf.write(wav, a16, 16000)
    log("Speech: %.1f s" % secs)

    import importlib
    spo = importlib.import_module("stream_pipeline_online")      # Ditto's own module (from its code folder)
    times = []

    class Timed(spo.VideoWriterByImageIO):
        def __call__(self, img, fmt="bgr"):
            times.append(time.time())
            super().__call__(img, fmt)

    spo.VideoWriterByImageIO = Timed
    t = time.time()
    SDK = spo.StreamSDK(cfg_pkl, data_root, **replace)
    log("Ditto: networks ready in %.1f s" % (time.time() - t))
    ff = importlib.import_module("imageio_ffmpeg").get_ffmpeg_exe()

    try:
        photos = sorted(list(ctx.inputs["photos"] or []), key=lambda f: f.name)
    except Exception:  # noqa: BLE001
        photos = []
    report = {"device": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "cpu", "speech_s": secs, "runs": []}
    plan = []
    for i, f in enumerate(photos[:int(ctx.params.get("max_photos") or 2)]):
        p = f.path
        plan.append((p, "neutral", None, True))           # full speed
        plan.append((p, "neutral", None, False))          # at the speed of speech
        if i == 0:
            plan.append((p, "emo5", None, True))
            plan.append((p, "emo0", None, True))
            plan.append((p, "neutral", 10, True))         # fewer diffusion steps
    for p, emo, steps, fast in plan:
        name = os.path.splitext(os.path.basename(p))[0]
        tag = "%s-%s%s%s" % (name, emo, "" if steps is None else "-s%d" % steps, "" if fast else "-live")
        try:
            del times[:]
            kw = {"online_mode": True, "emo": EMO[emo]}
            if steps:
                kw["sampling_timesteps"] = steps
            t0 = time.time()
            tmp = os.path.join(d, "out-%s.mp4" % tag)
            SDK.setup(p, tmp, **kw)
            t_setup = time.time() - t0
            n = int(np.ceil(secs * 25))
            SDK.setup_Nd(N_d=n, fade_in=-1, fade_out=-1, ctrl_info={})
            chunk = (3, 5, 2)
            audio = np.concatenate([np.zeros((chunk[0] * 640,), np.float32), a16], 0)
            split = int(sum(chunk) * 0.04 * 16000) + 80
            t_feed = time.time()
            for k, i0 in enumerate(range(0, len(audio), chunk[1] * 640)):
                if not fast:                               # 200 ms of sound every 200 ms, like a call
                    wait = t_feed + k * 0.2 - time.time()
                    if wait > 0:
                        time.sleep(wait)
                c = audio[i0:i0 + split]
                if len(c) < split:
                    c = np.pad(c, (0, split - len(c)))
                SDK.run_chunk(c, chunk)
            SDK.close()
            t_end = time.time()
            got = len(times)
            first = (times[0] - t_feed) if times else None
            fps = (got - 1) / max(1e-3, times[-1] - times[0]) if got > 1 else 0.0
            lag = [times[j] - (t_feed + j / 25.0) for j in range(got)]
            r = {"tag": tag, "frames": got, "setup_s": round(t_setup, 2), "first_frame_s": round(first or -1, 2),
                 "fps": round(fps, 1), "total_s": round(t_end - t_feed, 2),
                 "lag_end_s": round(lag[-1], 2) if lag else None}
            report["runs"].append(r)
            log("%s: %s" % (tag, json.dumps(r)))
            ctx.progress(min(95, 100 * len(report["runs"]) / len(plan)), tag)
            mp4 = ctx.output("videos", "talk-%s.mp4" % tag)
            os.system('"%s" -loglevel error -y -i "%s" -i "%s" -map 0:v -map 1:a -c:v copy -c:a aac -shortest "%s"' % (
                ff, SDK.tmp_output_path, wav, mp4))
            try:
                import cv2
                cap = cv2.VideoCapture(SDK.tmp_output_path)
                n_all = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or got
                pics = []
                for j in range(6):
                    cap.set(cv2.CAP_PROP_POS_FRAMES, int(j * (n_all - 1) / 5))
                    ok, fr = cap.read()
                    if ok:
                        pics.append(cv2.resize(fr, (int(fr.shape[1] * 360 / fr.shape[0]), 360)))
                cap.release()
                if pics:
                    cv2.imwrite(ctx.output("videos", "sheet-%s.jpg" % tag), np.hstack(pics), [cv2.IMWRITE_JPEG_QUALITY, 85])
            except Exception as e:  # noqa: BLE001
                log("sheet: %s" % e)
        except Exception as e:  # noqa: BLE001
            import traceback
            log("%s failed: %s" % (tag, traceback.format_exc()[-1500:]))
            report["runs"].append({"tag": tag, "error": str(e)[:300]})
        if torch.cuda.is_available():
            log("  peak GPU %.2f GB" % (torch.cuda.max_memory_allocated() / 1e9))
    ctx.write_json("speed", "speed.json", report)
    ctx.progress(100, "done")
    ok = [r for r in report["runs"] if "fps" in r]
    return {"runs": len(ok), "best_fps": max([r["fps"] for r in ok] or [0])}
