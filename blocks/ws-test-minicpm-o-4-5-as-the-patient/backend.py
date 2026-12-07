# ── EsaSim block ──────────────────────────────────────────────────────
# Test MiniCPM-o 4.5 as the patient (ws-test-minicpm-o-4-5-as-the-patient) · version 3 · worker block, Python: def run(ctx)
# One model hears the therapist, answers in role and speaks with a cloned voice: memory, latency, text and audio, English and Italian
# Workspace: Gianluca De Novi's workspace · Author: Gianluca De Novi
# Saved: 2026-12-06
#
# Inputs   ctx.inputs["id"] is a list of files: .path .name .size .read_text() .read_json()
#   (none)
# Outputs  ctx.output("id", "name.ext") is the path to write; ctx.write_json / ctx.write_text
#   audio       Files (wav)               Audio
#   transcript  Text (md)                 Transcript
#   speed       Items (json)              Speed
#   telemetry   Live telemetry            ctx.telemetry("channel", data) while it runs
# Settings ctx.params["key"]
#   (none)
# Runs on  NVIDIA GPU. Return a dict to fill the "result" output.
# Packages torch[cuda], transformers==4.51.0, accelerate, bitsandbytes, minicpmo-utils[all]>=1.0.5,<=1.0.6, huggingface_hub>=0.26,<1.0, kokoro>=0.9.4, misaki[en]>=0.9.4, librosa, soundfile, numpy (installed by the worker with pip when missing)
# EsaSim rewrites these lines from the block's definition each time it is saved: change the definition, not them.
# ── end of EsaSim block header ────────────────────────────────────────

"""Test MiniCPM-o 4.5 (OpenBMB, Apache-2.0) as the virtual patient: one model hears the therapist, answers in role and
speaks with a cloned voice. On this worker: memory, time to the first sound, speed of speech, what it says, how it
sounds, in English and Italian. The therapist's lines are spoken by Kokoro; the patient's voice is cloned from a short
Kokoro clip (the voice the patient has today). Writes turn-*.wav, transcript.md and speed.json."""
import json
import os
import time

REPO = "openbmb/MiniCPM-o-4_5"
CASES = {
    "en": {
        "voice": ("am_michael", "a"), "therapist": ("af_heart", "a"),
        "persona": ("You are Marco, 34, in your first therapy session. You lost your job as a logistics manager four "
                    "months ago and have felt low since: you sleep badly, avoid friends, and feel like a failure in "
                    "front of your wife. You are ambivalent about therapy: polite but guarded, short answers at first, "
                    "you open up a little only when the therapist is warm and listens. Never say you are an AI. Speak "
                    "naturally, like a real person on a video call: one to three sentences, with hesitations."),
        "ref_text": "Well, I'm not really sure where to start. It's been a strange few months, to be honest.",
        "turns": ["Hi Marco, thank you for coming today. How are you feeling right now?",
                  "That sounds really heavy. What has been the hardest part of these last months?",
                  "It makes sense that you'd feel that way. How are things with your wife?"],
    },
    "it": {
        "voice": ("im_nicola", "i"), "therapist": ("if_sara", "i"),
        "persona": ("Sei Marco, 34 anni, alla prima seduta di psicoterapia. Hai perso il lavoro di responsabile della "
                    "logistica quattro mesi fa e da allora ti senti giu: dormi male, eviti gli amici e ti senti un "
                    "fallito davanti a tua moglie. Sei ambivalente: gentile ma sulla difensiva, risposte brevi. Non "
                    "dire mai di essere un'IA. Parla in italiano, in modo naturale, da una a tre frasi, con esitazioni."),
        "ref_text": "Mah, non so bene da dove cominciare. Sono stati mesi strani, a dire la verita.",
        "turns": ["Ciao Marco, grazie di essere venuto. Come ti senti in questo momento?",
                  "Capisco, sembra molto pesante. Qual e stata la parte piu difficile di questi mesi?"],
    },
}


def data_base():
    base = os.environ.get("ESASIM_DATA_DIR")
    if not base:
        here = os.path.abspath(os.getcwd())
        jobs = os.path.dirname(os.path.dirname(here))
        base = os.path.dirname(jobs) if os.path.basename(jobs) == "jobs" else here
    if "onedrive" in base.lower():
        base = os.path.join(os.path.expanduser("~"), ".cache", "esasim")
    os.environ.setdefault("HF_HOME", os.path.join(base, "cache", "huggingface"))
    os.environ["HF_HUB_DISABLE_XET"] = "1"
    return base


def run(ctx):
    data_base()
    import numpy as np
    import torch
    log = ctx.log
    gpu = torch.cuda.get_device_properties(0)
    log("GPU: %s, %.1f GB, compute %d.%d" % (gpu.name, gpu.total_memory / 1e9, gpu.major, gpu.minor))
    import transformers
    log("transformers %s, torch %s" % (transformers.__version__, torch.__version__))

    from huggingface_hub import snapshot_download
    t = time.time()
    log("MiniCPM-o 4.5: getting the weights (about 18 GB the first time)")
    path = snapshot_download(REPO)
    log("weights on disk (%.0f s)" % (time.time() - t))

    # what the model is made of, without memory: the language model is quantised to 4 bits, the rest stays fp16
    from transformers import AutoConfig, AutoModel, BitsAndBytesConfig
    from accelerate import init_empty_weights
    cfg = AutoConfig.from_pretrained(path, trust_remote_code=True)
    with init_empty_weights():
        empty = AutoModel.from_config(cfg, trust_remote_code=True)
    tops = [n for n, _ in empty.named_children()]
    sizes = {n: round(sum(p.numel() for p in m.parameters()) / 1e9, 2) for n, m in empty.named_children()}
    log("parts (billions of parameters): %s" % sizes)
    del empty
    keep = [n for n in tops if n != "llm"]
    dtype = torch.bfloat16 if gpu.major >= 8 else torch.float16          # Volta has no bfloat16
    q = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=dtype,
                           bnb_4bit_use_double_quant=True, llm_int8_skip_modules=keep)
    t = time.time()
    model = AutoModel.from_pretrained(path, trust_remote_code=True, attn_implementation="sdpa", torch_dtype=dtype,
                                      init_vision=False, init_audio=True, init_tts=True,
                                      quantization_config=q, device_map={"": 0}, low_cpu_mem_usage=True)
    model.eval()
    model.init_tts()
    log("model ready in %.0f s (%s, language model in 4 bits); GPU memory %.2f GB" % (
        time.time() - t, dtype, torch.cuda.memory_allocated() / 1e9))

    from kokoro import KPipeline
    import librosa
    import soundfile as sf
    import importlib

    def load_audio(f, sr=16000):                 # what s3tokenizer.load_audio does, without torchaudio.load
        if isinstance(f, (str, os.PathLike)):
            a, r = sf.read(str(f), dtype="float32", always_2d=False)
            a = a.mean(axis=1) if a.ndim > 1 else a
            a = librosa.resample(a, orig_sr=r, target_sr=sr) if r != sr else a
        else:
            a = f.detach().cpu().numpy() if torch.is_tensor(f) else np.asarray(f, np.float32)
            a = a.reshape(-1).astype(np.float32)
        return torch.from_numpy(np.ascontiguousarray(a))
    def ta_load(path, *a, **k):                  # torchaudio.load without torchcodec: (channels x samples, rate)
        x, r = sf.read(str(path), dtype="float32", always_2d=True)
        return torch.from_numpy(np.ascontiguousarray(x.T)), r
    try:
        importlib.import_module("torchaudio").load = ta_load
    except Exception as e:  # noqa: BLE001
        log("patch torchaudio: %s" % e)
    for name in ("s3tokenizer", "s3tokenizer.utils"):
        try:
            importlib.import_module(name).load_audio = load_audio
        except Exception as e:  # noqa: BLE001
            log("patch %s: %s" % (name, e))
    report = {"gpu": gpu.name, "dtype": str(dtype), "mem_after_load_gb": round(torch.cuda.memory_allocated() / 1e9, 2), "cases": {}}
    md = ["# MiniCPM-o 4.5 as the patient\n"]
    for lang, case in CASES.items():
        try:
            tts = {k: KPipeline(lang_code=v[1]) for k, v in (("voice", case["voice"]), ("therapist", case["therapist"]))}

            def say(who, text):
                v = case[who][0]
                a = np.concatenate([np.asarray(x, np.float32) for _, _, x in tts[who](text, voice=v)])
                return librosa.resample(a, orig_sr=24000, target_sr=16000).astype(np.float32)

            ref = say("voice", case["ref_text"])
            sf.write(ctx.output("audio", "voice-reference-%s.wav" % lang), ref, 16000)
            sys_msg = {"role": "system", "content": ["Clone the voice in the provided audio prompt.", ref, case["persona"]]}
            sid = "s-" + lang
            model.init_tts()
            model.reset_session(reset_token2wav_cache=True)
            model.init_token2wav_cache(prompt_speech_16k=ref)
            t = time.time()
            model.streaming_prefill(session_id=sid, msgs=[sys_msg], omni_mode=False, is_last_chunk=True)
            log("[%s] persona and voice ready in %.2f s" % (lang, time.time() - t))
            md.append("\n## %s\n" % ("English" if lang == "en" else "Italiano"))
            turns = []
            for i, line in enumerate(case["turns"]):
                user = say("therapist", line)
                sf.write(ctx.output("audio", "turn-%s-%d-therapist.wav" % (lang, i + 1)), user, 16000)
                t0 = time.time()
                chunks = [user[k:k + 16000] for k in range(0, len(user), 16000)]
                if len(chunks[-1]) < 16000:
                    chunks[-1] = np.pad(chunks[-1], (0, 16000 - len(chunks[-1])))
                for j, c in enumerate(chunks):
                    model.streaming_prefill(session_id=sid, msgs=[{"role": "user", "content": [c]}], omni_mode=False,
                                            is_last_chunk=j == len(chunks) - 1)
                t_heard = time.time()
                audios, texts, first = [], [], None
                for wav, txt in model.streaming_generate(session_id=sid, generate_audio=True, use_tts_template=True,
                                                         enable_thinking=False, do_sample=True, max_new_tokens=300,
                                                         length_penalty=1.1):
                    if wav is not None and first is None:
                        first = time.time()
                    if wav is not None:
                        audios.append(wav if torch.is_tensor(wav) else torch.as_tensor(wav))
                    if txt:
                        texts.append(str(txt))
                t_end = time.time()
                out = torch.cat([a.reshape(1, -1).float().cpu() for a in audios], dim=-1)[0].numpy() if audios else np.zeros(1, np.float32)
                secs = len(out) / 24000.0
                sf.write(ctx.output("audio", "turn-%s-%d-patient.wav" % (lang, i + 1)), out, 24000)
                text = "".join(texts).strip()
                r = {"therapist": line, "patient": text, "hear_s": round(t_heard - t0, 2),
                     "first_sound_s": round((first or t_end) - t_heard, 2), "total_s": round(t_end - t_heard, 2),
                     "speech_s": round(secs, 2), "realtime_factor": round(secs / max(1e-3, t_end - t_heard), 2),
                     "gpu_peak_gb": round(torch.cuda.max_memory_allocated() / 1e9, 2)}
                turns.append(r)
                log("[%s] turn %d: %s" % (lang, i + 1, json.dumps(r, ensure_ascii=False)))
                md.append("**Therapist:** %s\n\n**Patient:** %s\n\n_first sound %.2f s after the end of the question, %.1f s of speech made in %.1f s_\n" % (
                    line, text, r["first_sound_s"], secs, r["total_s"]))
                ctx.progress(min(95, 5 + 90 * (len(md)) / 8.0), "%s turn %d" % (lang, i + 1))
            report["cases"][lang] = turns
        except Exception as e:  # noqa: BLE001
            import traceback
            log("[%s] failed: %s" % (lang, traceback.format_exc()[-2500:]))
            report["cases"][lang] = {"error": str(e)[:500]}
    with open(ctx.output("transcript", "transcript.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    ctx.write_json("speed", "speed.json", report)
    ctx.progress(100, "done")
    return {"cases": len(report["cases"])}
