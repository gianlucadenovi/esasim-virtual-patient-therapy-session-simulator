# ── EsaSim block ──────────────────────────────────────────────────────
# Virtual patient · test the photo faces (ws-virtual-patient-test-the-photo-faces) · version 11 · worker block, Python: def run(ctx)
# Checks each patient's photo for MuseTalk (face box, blended area) and makes it speak a test sentence; measures speed and GPU memory
# Workspace: Gianluca De Novi's workspace · Author: Gianluca De Novi
# Saved: 2026-12-06
#
# Inputs   ctx.inputs["id"] is a list of files: .path .name .size .read_text() .read_json()
#   photos      Files (png, jpg, jpeg, webp) Photos · avatar/photo/<patient>.png from the project's assets (marco, giulia, luca, sara)
# Outputs  ctx.output("id", "name.ext") is the path to write; ctx.write_json / ctx.write_text
#   checks      Files (jpg)               Checks · check-<name>.jpg: the face box and the blended area; mouth-<name>.jpg: six frames of the mouth
#   videos      Files (webm)              Videos · talk-<name>.webm: the photo speaking a sentence, with sound
#   speed       Metrics (json)            Speed · Frames per second, the size of the live video pieces, GPU memory
#   telemetry   Live telemetry            ctx.telemetry("channel", data) while it runs
# Inner    ctx.parts["id"]: the blocks this one holds (.params, .make(...) for sensors and actuators, .run(...) for blocks, and their functions)
#   talk        MuseTalk ·ws-musetalk-talker v7
# Settings ctx.params["key"]
#   (none)
# Runs on  NVIDIA GPU. Return a dict to fill the "result" output.
# Packages torch[cuda], diffusers==0.32.2, transformers==4.47.1, huggingface_hub>=0.26,<1.0, tokenizers>=0.21,<0.22, kokoro>=0.9.4, misaki[en]>=0.9.4, av, opencv-python, numpy, accelerate, safetensors, soundfile (installed by the worker with pip when missing)
# EsaSim rewrites these lines from the block's definition each time it is saved: change the definition, not them.
# ── end of EsaSim block header ────────────────────────────────────────

"""Photo faces: checks each patient's photo for MuseTalk and makes it speak a test sentence.

For every photo wired in (avatar/photo/<name>.png or .jpg, the name being the patient's: marco, giulia, luca, sara):
finds the face, shows the box and the blended area (check-<name>.jpg), makes the face say a sentence in the patient's
voice (talk-<name>.webm, with sound), and measures how fast it is on this GPU (speed.json): frames per second, the
size of the video pieces a live session sends, and the GPU memory used."""
import json
import os
import time

VOICES = {"marco": "am_michael", "luca": "am_adam", "giulia": "af_heart", "sara": "af_bella"}
LINES = {
    "marco": "I don't really know why I'm here. Elena thought it would help. I just feel tired all the time, you know?",
    "luca": "Look, I'm only here because HR said I have to be. So let's just get this over with, all right?",
    "giulia": "It happened again on the train last week. My heart was pounding and I thought I was going to die.",
    "sara": "Sorry, I'm not very good at this. I don't really know what to say. Is that okay?",
}


def run(ctx):
    import cv2
    import numpy as np
    import torch
    os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
    os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
    # the models go into the worker's data folder, as the session's do (a home folder can be small)
    base = os.environ.get("ESASIM_DATA_DIR")
    if not base:
        here = os.path.abspath(os.getcwd())
        jobs = os.path.dirname(os.path.dirname(here))
        base = os.path.dirname(jobs) if os.path.basename(jobs) == "jobs" else here
    if "onedrive" in base.lower():
        base = os.path.join(os.path.expanduser("~"), ".cache", "esasim")
    hf = os.path.join(base, "cache", "huggingface")
    os.makedirs(hf, exist_ok=True)
    os.environ.setdefault("HF_HOME", hf)
    import shutil
    ctx.log("Models in %s (%.1f GB free there)" % (hf, shutil.disk_usage(hf).free / 1e9))
    try:
        given = list(ctx.inputs["photos"] or [])
    except Exception:  # noqa: BLE001
        given = []
    photos = [f for f in given if f.name.lower().rsplit(".", 1)[-1] in ("png", "jpg", "jpeg", "webp")]
    if not photos:
        raise ValueError("No photo came in: put the patients' photos in the project's assets as avatar/photo/<name>.png (marco, giulia, luca, sara).")
    if not torch.cuda.is_available():
        raise RuntimeError("This needs an NVIDIA GPU the worker can use (torch sees none here).")
    dev = "cuda"
    ctx.log("GPU: %s, %.1f GB" % (torch.cuda.get_device_name(0), torch.cuda.get_device_properties(0).total_memory / 1e9))
    T = ctx.parts["talk"]
    t = time.time()
    talker = T.Talker(device=dev, log=ctx.log)
    load_s = time.time() - t
    from kokoro import KModel, KPipeline
    kmodel = KModel(repo_id="hexgrad/Kokoro-82M").to(dev).eval()
    pipes = {}
    report = {"gpu": torch.cuda.get_device_name(0), "load_s": round(load_s, 1), "faces": {}}
    for i, f in enumerate(photos):
        name = os.path.splitext(os.path.basename(f.name))[0].lower()
        ctx.progress(10 + 80 * i / len(photos), name)
        img = cv2.imdecode(np.fromfile(f.path, np.uint8), cv2.IMREAD_COLOR)
        # a large photo gains nothing: the face is drawn at 256 px; keep the frame near a video call's size
        H, W = img.shape[:2]
        s = min(1.0, 1100.0 / max(H, W))
        if s < 1:
            img = cv2.resize(img, (int(W * s) // 2 * 2, int(H * s) // 2 * 2), interpolation=cv2.INTER_AREA)
        t = time.time()
        m = talker.prepare(img)
        prep_s = time.time() - t
        # what was found: the MuseTalk box (green), the blended area (red), the points
        dbg = img.copy()
        x1, y1, x2, y2 = m["box"]
        cv2.rectangle(dbg, (x1, y1), (x2, y2), (0, 255, 0), 2)
        dbg[..., 2] = np.maximum(dbg[..., 2], (m["mask"] * 0.6).astype(np.uint8))
        rx1, ry1, rx2, ry2 = m["region"]
        cv2.rectangle(dbg, (rx1, ry1), (rx2, ry2), (255, 200, 0), 1)
        cv2.imwrite(ctx.output("checks", "check-%s.jpg" % name), dbg)
        # the voice
        voice = VOICES.get(name, "af_heart")
        if voice[0] not in pipes:
            pipes[voice[0]] = KPipeline(lang_code=voice[0], repo_id="hexgrad/Kokoro-82M", model=kmodel)
        chunks = []
        for res in pipes[voice[0]](LINES.get(name, LINES["marco"]), voice=voice, speed=1.0, split_pattern=None):
            a = res.audio if hasattr(res, "audio") else res[2]
            if a is not None:
                chunks.append(a.detach().float().cpu().numpy())
        a24 = np.concatenate(chunks)
        a16 = T.resample(a24, 24000, 16000)
        dur = len(a16) / 16000
        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats()
        talker.speak(m, a16[:16000], fps=25, batch=16)          # warm-up (cuDNN picks its kernels once)
        t = time.time()
        frames = talker.speak(m, a16, fps=25, batch=16)
        torch.cuda.synchronize()
        gen_s = time.time() - t
        sd_split = dict(talker.stats)
        if talker.tiny is None:
            from diffusers import AutoencoderTiny
            talker.tiny = AutoencoderTiny.from_pretrained("madebyollin/taesd").to(dev, talker.dtype).eval()
            talker.speak(m, a16[:16000], fps=25, batch=16)
        t = time.time()
        frames_t = talker.speak(m, a16, fps=25, batch=16)
        torch.cuda.synchronize()
        tiny_s = time.time() - t
        tiny_split = dict(talker.stats)
        talker.tiny = None
        pick = [frames_t[int(j * (len(frames_t) - 1) / 5)] for j in range(6)]
        cv2.imwrite(ctx.output("checks", "mouth-%s-tiny.jpg" % name), np.hstack(pick))
        ctx.log("%s: SD decoder %.0f fps %s | tiny decoder %.0f fps %s" % (name, len(frames) / gen_s, sd_split, len(frames_t) / tiny_s, tiny_split))
        # the pieces a live session would send: 1 s each, at most 29 KB
        t = time.time()
        sizes = []
        for k in range(0, len(frames), 25):
            sizes.append(len(T.Talker.webm(frames[k:k + 25], 25, 140, max_bytes=29000)))
        enc_s = time.time() - t
        T.Talker.full_video(ctx.output("videos", "talk-%s.webm" % name), m, frames, a24)
        # six frames of the mouth, side by side
        pick = [frames[int(j * (len(frames) - 1) / 5)] for j in range(6)]
        cv2.imwrite(ctx.output("checks", "mouth-%s.jpg" % name), np.hstack(pick))
        r = {"photo": f.name, "size": [int(img.shape[1]), int(img.shape[0])], "box": m["box"], "region": m["region"],
             "seconds_of_speech": round(dur, 2), "frames": len(frames), "prepare_s": round(prep_s, 2),
             "generate_s": round(gen_s, 2), "fps": round(len(frames) / max(1e-6, gen_s), 1),
             "encode_s": round(enc_s, 2), "piece_kb": [round(x / 1024, 1) for x in sizes],
             "peak_gpu_gb": round(torch.cuda.max_memory_allocated() / 1e9, 2), "split": dict(talker.stats),
             "free_gpu_gb": round(torch.cuda.mem_get_info()[0] / 1e9, 2)}
        report["faces"][name] = r
        ctx.log("%s: %d frames for %.1f s of speech in %.2f s (%.0f fps; %s), pieces %s KB, peak GPU %.2f GB, free on the card %.2f GB" % (
            name, len(frames), dur, gen_s, r["fps"], r["split"], r["piece_kb"], r["peak_gpu_gb"], r["free_gpu_gb"]))
    report["gpu_reserved_gb"] = round(torch.cuda.memory_reserved() / 1e9, 2)
    ctx.write_json("speed", "speed.json", report)
    ctx.progress(100, "done")
    return {"faces": len(report["faces"]), "fps": min(f["fps"] for f in report["faces"].values())}
