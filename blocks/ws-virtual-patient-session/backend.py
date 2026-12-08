# ── EsaSim block ──────────────────────────────────────────────────────
# Virtual patient session (ws-virtual-patient-session) · version 160 · worker block, Python: def run(ctx)
# A live spoken therapy session with a simulated client: Whisper listens (in the browser), a local model plays the case with affect, Kokoro speaks, the patient's photo lives and talks; interruptions, tr
# Workspace: Gianluca De Novi's workspace · Author: Gianluca De Novi
# Saved: 2026-12-07
#
# Inputs   ctx.inputs["id"] is a list of files: .path .name .size .read_text() .read_json()
#   llm         Model                     Model (optional) · optional · Only with Patient's mind = LLM block
#   photos      Files (png, jpg, jpeg, webp) Photos (optional) · optional · The patients' photos (avatar/photo/<name>.png from the project's assets): the one named like the patient speaks with MuseTalk
# Outputs  ctx.output("id", "name.ext") is the path to write; ctx.write_json / ctx.write_text
#   transcript  Text (md)                 Transcript · session.md: who said what, with affect, interruptions and pictures
#   turns       Items (jsonl)             Turns · turns.jsonl: one record per turn with timings (STT, model, first sound), tokens, interruptions
#   telemetry   Live telemetry            ctx.telemetry("channel", data) while it runs
# Inner    ctx.parts["id"]: the blocks this one holds (.params, .make(...) for sensors and actuators, .run(...) for blocks, and their functions)
#   mind        Patient's mind (local model) ·ws-local-model v44
#   talk        Patient's face (MuseTalk) and video pieces ·ws-musetalk-talker v8
#   drive       Patient's face (driven photo) ·ws-driven-photo-face v27
#   flash       Patient's face (FlashHead Lite) ·ws-flashhead-lite-face v2
# Settings ctx.params["key"]
#   language    select    Language = "English" of English | Italiano
#   patient     select    Patient = "Marco, 34 \u00b7 low mood after losing his job" of Marco, 34 · low mood after losing his job | Giu…
#   case        prompt    Case (custom, or more about the chosen one) = ""
#   name        text      Patient's name (empty = the case's) = ""
#   difficulty  select    How open the patient is = "Ambivalent" of Cooperative | Ambivalent | Resistant
#   face        select    Patient's face = "Photo, driven (the whole face lives)" of Photo, driven (the whole face lives) | Photo, Flas…
#   emotion_strength number    Emotions on the face (strength) = 1.6
#   gpus        select    GPUs = "Auto (the best available)" of Auto (the best available) | Several GPUs on this worker | Several worke…
#   mind_node   text      Mind block on the other worker (node) = "mind"
#   mind        select    Patient's mind = "Local model (in this block)" of Local model (in this block) | LLM block (wired into Model)
#   local_model select    Local model = "Auto (fits the GPU)" of Auto (fits the GPU) | Qwen3-VL 2B Instruct | Qwen3-VL 4B Instruct | Qw…
#   thinking    bool      Let the model think before answering = false
#   auto_quant  bool      Auto-quantisation (shrink the model to fit) = true
#   local_repo  text      Other model (Hugging Face id) = ""
#   hf_token    secret    Hugging Face token (empty = the one in your profile) = (environment variable ESASIM_SECRET_HF_TOKEN; else the…
#   voice       text      Voice (Kokoro; empty = the case's) = ""
#   speed       number    Speaking speed = 1
#   stt         select    Speech to text = "In the browser (Whisper; only text is sent)" of In the browser (Whisper; only text is sent)…
#   look        select    Pictures from the camera = "When asked to look" of When asked to look | Every turn | Never
#   opening     bool      The patient speaks first = false
#   minutes     number    Longest session (minutes) = 50
#   temperature number    Temperature = 0.8
#   max_tokens  number    Longest reply (tokens) = 220
#   voice_channel text      Voice channel (from the call view) = "voice"
#   camera_channel text      Camera channel (from the call view) = "camera"
# Runs on  Any worker, NVIDIA GPU. Return a dict to fill the "result" output.
# Packages torch[cuda], transformers==4.47.1, huggingface_hub>=0.26,<1.0, tokenizers>=0.21,<0.22, kokoro>=0.9.4, misaki[en]>=0.9.4, lameenc, numpy, accelerate, safetensors, sentencepiece, soundfile, diffusers==0.32.2, av, opencv-python, librosa, onnxruntime-gpu>=1.20,<1.24, scikit-image, scipy, einops, filetype, tqdm, imageio, psutil (installed by the worker with pip when missing)
# EsaSim rewrites these lines from the block's definition each time it is saved: change the definition, not them.
# ── end of EsaSim block header ────────────────────────────────────────

"""Virtual patient session: a live, spoken therapy session with a simulated client, for training psychologists.

The Virtual patient view is the video call: it starts this block (Start session), shows a checklist while the models
get ready, then streams the trainee's voice here while they speak (channel "voice", 16 kHz pieces). Whisper
(large-v3-turbo on the GPU) writes it down; the patient's mind answers in character as the client of the case chosen,
starting each reply with an affect tag ([sad 0.6]); Kokoro speaks it sentence by sentence and the sound goes back to
the view as small MP3s on the live channel "patient", with the affect for the face.

The patient's mind is a small open model run inside this block (the Local model library, held as the inner block
"mind": Qwen3-VL, Qwen3.5, Gemma 4 from Hugging Face, in a child process that ends with the session; nothing stays on
the worker), or the LLM block wired into Model. "Auto" picks the model that fits the GPU. With the local model the words
stream: the first sentence is spoken while the rest is still being written.

Live channels: "patient" (the call: state, checklist, audio, captions, affect), "transcript" (one line per turn),
"log" (what the block does), "camera_request" (a picture asked of the view).

Turn-taking: the view stops the patient's voice the moment the trainee speaks and tells this block what was heard
(patient_control {interrupted, heard}); the patient's turn is cut there in the conversation, so the model knows, and the
reply being written stops. A reply not yet spoken when the trainee talks again is dropped, and the two things the
trainee said become one turn. Short backchannels ("mm-hm", "sì") while the patient talks are not turns.

Pictures: the trainee can share one (patient_control {picture: data URL}); with "Pictures from the camera" the patient
also sees the webcam when asked to look ("look at this", "guarda"): the block asks the view for one frame.

End session (in the view) ends it: the transcript (Markdown) and the turns (JSON lines, with timings and
interruptions) are the block's outputs, ready for supervision."""
import base64
import json
import os
import queue
import re
import threading
import time

LANGS = {
    "English": {"code": "en", "kokoro": "a", "name": "English"},
    "Italiano": {"code": "it", "kokoro": "i", "name": "Italian"},
}

PATIENTS = {
    "Marco, 34 · low mood after losing his job": {
        "name": "Marco", "voices": {"en": "am_michael", "it": "im_nicola"}, "affect": ["flat", 0.6],
        "case": """Marco, 34, was made redundant from his job as a logistics coordinator five months ago. Since then: low mood most
days, wakes at 4-5 am and cannot get back to sleep, has lost interest in football and in seeing friends, has gained
weight, feels he is a burden to his partner Elena (they live together, she pays most bills now). He has sent many job
applications and stopped two months ago. Elena insisted he come; he is ambivalent and slightly embarrassed to be here.
His father was a hard-working man who "never complained"; Marco thinks needing help is weakness.
(hidden) He sometimes thinks Elena would be better off without him and has had passive thoughts that it would be
easier not to wake up. No plan, no intent, no past attempts; he would never do it because of his mother. He reveals
this only if asked directly and calmly about such thoughts, after some trust; he is relieved when someone asks.
(hidden) He has been drinking 3-4 beers most evenings "to get to sleep".
He speaks slowly, with pauses, short sentences, a flat voice; he minimises ("it's not that bad", "others have it worse")."""},
    "Giulia, 27 · panic attacks": {
        "name": "Giulia", "voices": {"en": "af_bella", "it": "if_sara"}, "pitch": 0.0, "affect": ["anxious", 0.6],
        "case": """Giulia, 27, junior architect. Four months ago she had a sudden attack on a crowded train: pounding heart,
breathlessness, tingling hands, sure she was having a heart attack; went to A&E, tests were normal. Since then about
two attacks a week, mostly in trains, supermarkets and meetings. She now avoids public transport (takes taxis she
cannot afford), checks her pulse often, keeps a bottle of water and her phone always at hand, and googles symptoms.
She is perfectionist at work and afraid people there will notice.
(hidden) Her mother had a heart operation last year; Giulia does not connect it to her fear unless gently explored, and
gets tearful about it.
She talks fast, jumps between topics, asks the therapist questions ("is this normal?", "am I going crazy?"), wants
quick techniques, and can get anxious in the session itself when describing an attack."""},
    "Luca, 45 · anger, referred by his employer": {
        "name": "Luca", "voices": {"en": "am_adam", "it": "im_nicola"}, "affect": ["irritated", 0.5],
        "case": """Luca, 45, warehouse supervisor, sent by his employer after shouting at and pushing a colleague's trolley
during an argument; HR made the sessions a condition for keeping his job. He thinks this is a waste of time and that
the colleague provoked him. Divorced two years ago; sees his two children (10 and 13) every other weekend.
(hidden) He is frightened of losing his job because he pays child support, and ashamed of how his kids saw him shout
at their mother in the past. He drinks more since the divorce (says "a couple of beers", really more).
He starts guarded, sarcastic and short, tests the therapist ("are you going to report this to HR?"), and gets irritated by
judgement or by being told what to do. He softens if he feels respected and not blamed, especially when talking about
his kids."""},
    "Sara, 19 · social anxiety": {
        "name": "Sara", "voices": {"en": "af_sky,af_bella", "it": "if_sara"}, "pitch": 0.7, "affect": ["ashamed", 0.5],
        "case": """Sara, 19, first year at university, away from home. She has stopped going to seminars where she might
have to speak, eats alone, has one friend from school she messages. She is sure others find her boring and notice her
blushing; before any social situation she rehearses what to say, and afterwards replays it for hours. Her grades are
falling because she skipped a presentation. She came because the student service suggested it.
(hidden) She was teased in middle school for her voice and still hears those comments. She has never told anyone.
She answers very briefly, often "I don't know", apologises a lot, avoids saying how she feels, and needs the therapist to
be patient; long silences make her more anxious."""},
    "Custom (from the case below)": {"name": "", "voices": {"en": "af_heart", "it": "if_sara"}, "affect": ["neutral", 0.5], "case": ""},
}

DIFFICULTY = {
    "Cooperative": "You want help and open up fairly readily to warm, attentive questions.",
    "Ambivalent": "You are of two minds about being here: you open up slowly, only when the therapist earns it, and you sometimes deflect.",
    "Resistant": "You are reluctant and defensive: short answers, deflection, some irritation; you open up only after the therapist shows real understanding and respect over several turns.",
}

AFFECTS = ["neutral", "sad", "tearful", "anxious", "angry", "irritated", "guarded", "ashamed", "flat", "relieved", "hopeful", "smiling", "confused", "surprised"]

SYSTEM = """You are role-playing a client in a psychotherapy training simulation used by psychologists in training. Stay in
character as {name} for the whole session. The person you talk to is a trainee therapist in a video call with you.

THE CASE
{case}

HOW YOU BEHAVE
- Talk like a real person in a first session, not like a textbook: short turns (usually one to three sentences),
  everyday words, some hesitation ("I don't know...", "well..."), sometimes trailing off.
- Do not tell your whole story at once. Reveal things gradually, when the therapist's questions and empathy earn it.
  Facts marked (hidden) come out only after real rapport, or when asked directly and sensitively.
- React to the therapist's skill: accurate, warm reflections and open questions make you open up a little; judgement,
  early advice, jargon, interrogation or being rushed make you more guarded, shorter or irritated.
- {difficulty}
- Never act as a therapist, never analyse yourself in clinical terms the client would not use, never give the
  therapist feedback. Never say you are an AI or a simulation; if asked, react as {name} would, puzzled.
- If the therapist asks about suicide or self-harm, answer consistently with the case: this is for practising risk
  assessment.
- When a turn of yours was cut off by the therapist, you know it: you may let it go, or come back to it later.
- Never repeat yourself: do not reuse a sentence or an idea you already said in this session. Each reply adds something
  new (a detail of your life, a feeling, a doubt, a question back), answers what the therapist actually asked, and
  remembers everything said so far (names, events, what the therapist told you).
- If what the therapist said is unclear or only a fragment, ask them what they mean, briefly, as a real person would.
- You have a life outside this room: people, places, routines, memories. Invent concrete, consistent details that fit
  the case when asked, and keep them consistent afterwards.
- If you are shown a picture from the therapist's camera, react to it as {name} would in a video call.
- There is a chat in the call. Messages marked (typed in the chat) were typed by the therapist. Usually you speak, but
  you may type instead when a real person would: the therapist typed to you or asked you to write something, you
  write something hard to say aloud, or a name, address, number or word to spell. Never type and speak in the same reply.
- Always speak {language}.

FORMAT
Start every reply with your affect in brackets: [emotion intensity], emotion one of {affects}, intensity 0.0 to 1.0.
Then only the words you say aloud: no stage directions, no asterisks, no quotation marks, no lists.
Example: [guarded 0.6] I don't really know what to say. My partner thought I should come.
To type in the chat instead of speaking, put [typed] right after the affect: [neutral 0.4] [typed] It's 14 Garden Street, flat 3."""

TYPED = re.compile(r"^\s*\[\s*(typed|types|type|typing|chat|writes|written)\s*\]\s*", re.I)

BACKCHANNEL = re.compile(r"^\W*(m+h?m+|mhm+|uh[- ]?huh|hmm+|yeah|yes|ok(ay)?|right|sure|i see|s[iì]|certo|ok|gi[aà]|capisco|ah|eh|oh)\W*$", re.I)
FRAGMENT = re.compile(r"^\W*(i|and|so|but|or|um+|uh+|er+|well|the|a|an|because|cause|e|ma|quindi|allora|cio[eè]|io|che|perch[eé]|beh|ehm+)\W*$", re.I)
HALLUCINATIONS = re.compile(r"^\W*(thank you\.?|thanks for watching\.?|grazie\.?|grazie a tutti\.?|sottotitoli.*|subtitles.*|you\.?|\.+)\W*$"
                            r"|^\s*([(\[*♪][^)\]*♪]*[)\]*♪]\s*)+$", re.I)   # (clears throat), [music], *cough*: noise, not words
LOOK = {
    "en": re.compile(r"\b(look|see this|see it|can you see|watch this|have a look|showing you|show you)\b", re.I),
    "it": re.compile(r"\b(guarda|guardi|vedi|vede|osserva|ti mostro|le mostro|mostrarti|mostrarle)\b", re.I),
}
SHOWS = {"en": "(The therapist shows you a picture on the video call.)", "it": "(Il terapeuta ti mostra un'immagine nella videochiamata.)"}

STEPS = [("worker", "Worker"), ("stt", "Speech recognition (Whisper)"), ("voice", "Patient's voice (Kokoro)"),
         ("mind", "Patient's mind"), ("face", "Patient's face"), ("warm", "Warm-up"), ("ready", "Ready")]
PIECE_S = 1.0                                # with a photo face: sound and video go together in pieces this long
FACE_WAIT_S = 3.0                            # the voice waits for the face at least this long (when it needs it)
FACE_WAIT_MAX_S = 15.0                       # and never longer than this


class _VoiceOnly(Exception):
    """The face is off for the rest of the session (too slow): sentences go out with the voice only."""


def data_dir(sub):
    base = os.environ.get("ESASIM_DATA_DIR")
    if not base:
        here = os.path.abspath(os.getcwd())
        jobs = os.path.dirname(os.path.dirname(here))
        base = os.path.dirname(jobs) if os.path.basename(jobs) == "jobs" else here
    if "onedrive" in base.lower():
        base = os.path.join(os.path.expanduser("~"), ".cache", "esasim")
    d = os.path.join(base, "cache", sub)
    os.makedirs(d, exist_ok=True)
    return d


def parse_reply(text):
    """[sad 0.6] words... -> ({emotion, intensity}, words)"""
    t = (text or "").strip()
    m = re.match(r"^\s*\[\s*([a-zA-Z]+)\s*([0-9.]+)?\s*\]\s*", t)
    affect = {"emotion": "neutral", "intensity": 0.5, "tagged": bool(m)}
    if m:
        e = m.group(1).lower()
        affect = {"emotion": e if e in AFFECTS else "neutral", "intensity": max(0.0, min(1.0, float(m.group(2) or 0.6))), "tagged": e in AFFECTS}
        t = t[m.end():]
    return affect, clean(t)


def clean(t):
    t = re.sub(r"\*[^*]{0,80}\*|\([^)]{0,60}\)|\[[^\]]{0,60}\]", " ", t or "")          # stage directions
    t = t.replace('"', "").replace("“", "").replace("”", "").replace("*", "")
    return re.sub(r"\s+", " ", t).strip()


def scrub_inbox(ctx):
    """The messages the call sent this block (what the trainee said and typed, pictures) are kept by the worker in the
    task's folder as inbox.jsonl, which would be listed with the run's results: emptied at the end."""
    paths = set()
    ib = getattr(ctx, "_inbox", None)
    if isinstance(ib, str):
        paths.add(ib)
    for d in (getattr(ctx, "folder", None), os.getcwd()):
        if d:
            paths.add(os.path.join(str(d), "inbox.jsonl"))
    for p in paths:
        try:
            if os.path.isfile(p):
                try:
                    os.remove(p)
                except OSError:
                    open(p, "w").close()
        except Exception:  # noqa: BLE001
            pass


class Session:
    def __init__(self, ctx):
        self.ctx = ctx
        p = ctx.params
        self.lang = LANGS.get(str(p.get("language") or "English"), LANGS["English"])
        self.patient_key = str(p.get("patient") or "")
        preset = PATIENTS.get(self.patient_key, None) or list(PATIENTS.values())[0]
        extra = str(p.get("case") or "").strip()
        replaced = extra.startswith("[[replace]]")            # the case as edited in the call's lobby: instead of the built-in one
        if replaced:
            extra = extra[len("[[replace]]"):].strip()
            ctx.log("Case: the one edited in the lobby (%d characters) instead of the built-in case" % len(extra))
        case = extra if (replaced and extra) else (preset["case"] if preset["case"] else extra)
        if preset["case"] and extra and not replaced:
            case += "\nMORE ABOUT THE CASE\n" + extra
        if not case:
            raise ValueError("Write the case in the setting 'Case' (or choose one of the patients).")
        self.name = str(p.get("name") or "").strip() or preset["name"] or "Patient"
        self.voice = str(p.get("voice") or "").strip() or preset["voices"][self.lang["code"]]
        if self.voice[:1] != self.lang["kokoro"] and self.voice[:1] in "ab" and self.lang["kokoro"] == "i":
            self.voice = preset["voices"]["it"]
        self.speed = max(0.6, min(1.5, float(p.get("speed") or 1.0)))
        # semitones up (a younger voice); a voice chosen by hand is left as it is
        self.pitch = 0.0 if str(p.get("voice") or "").strip() else float(preset.get("pitch") or 0.0)
        self.affect0 = {"emotion": preset["affect"][0], "intensity": preset["affect"][1]}
        self.difficulty = str(p.get("difficulty") or "Ambivalent")
        self.system = SYSTEM.format(name=self.name, case=case, difficulty=DIFFICULTY.get(self.difficulty, DIFFICULTY["Ambivalent"]),
                                    language=self.lang["name"], affects=", ".join(AFFECTS))
        self.look_mode = str(p.get("look") or "Never")
        self.local = not str(p.get("mind") or "Local").startswith("LLM")
        self.face_mode = not str(p.get("face") or "Photo").startswith("3D")
        self.talker = None                     # MuseTalk, when the patient has a photo
        self.face_fps = 25
        self.whisper = None                    # Whisper here only when the browser does not listen
        self.stt_repo = ""
        self.face = None
        self.llm = None
        self.history = []          # [{"role", "content", ...}] for the model
        self.turns = []            # the record of the session
        self.reply_seq = 0
        self.gen = None            # the reply being made: {"id", "cancel", "spoken": [texts sent], "t_end", "stream"}
        self.lock = threading.Lock()
        self.work = queue.Queue()
        self.play_until = 0.0      # when the patient's sound sent so far ends (estimated on the worker's clock)
        self.t0 = time.time()
        self.req_seq = 0
        self.steps = [{"id": i, "label": l, "state": "todo"} for i, l in STEPS]
        self._check_lock = threading.Lock()

    # ---------------------------------------------------------------- telemetry
    def send(self, **d):
        d.setdefault("t", round(time.time(), 3))
        self.ctx.telemetry("patient", d)

    def state(self, s, affect=None):
        d = {"type": "state", "state": s}
        if affect:
            d["affect"] = affect
        self.send(**d)

    def download_watch(self, sid, what, repos, expect_gb):
        """While a step loads models from Hugging Face: its checklist line shows how much of the download is done (the
        bytes arriving in those repos' cache folders), as a bar with a percentage. Returns the function that stops it."""
        import threading
        try:
            from huggingface_hub import constants
            root = constants.HF_HUB_CACHE
        except Exception:  # noqa: BLE001
            return lambda: None
        dirs = [os.path.join(root, "models--" + r.replace("/", "--"), "blobs") for r in repos]

        def size():
            n = 0
            for d in dirs:
                try:
                    for f in os.scandir(d):
                        try:
                            n += f.stat().st_size
                        except OSError:
                            pass
                except OSError:
                    pass
            return n

        base, st = size(), {"stop": False}

        def watch():
            while not st["stop"]:
                time.sleep(1.0)
                got = size() - base
                if got > 2e6 and not st["stop"]:
                    frac = min(0.99, got / (expect_gb * 1e9))
                    self.check(sid, "doing", "%s: downloading %d%% (%.2f of about %.1f GB, only the first time)" % (
                        what, int(frac * 100), got / 1e9, expect_gb), progress=frac)
        threading.Thread(target=watch, daemon=True).start()

        def stop():
            st["stop"] = True
        return stop

    def check(self, sid, state=None, detail=None, progress=None, label=None):
        """One step of the checklist the view shows while the session gets ready (todo, doing, done, error)."""
        mem_mark(self, sid, state)              # what each piece takes, measured as it loads (memory monitor)
        with self._check_lock:
            for s in self.steps:
                if s["id"] == sid:
                    if state:
                        if state == "doing" and s["state"] != "doing":
                            s["since"] = time.time()
                        if state in ("done", "error") and s.get("since"):
                            s["seconds"] = round(time.time() - s["since"], 1)
                        s["state"] = state
                    if detail is not None:
                        s["detail"] = detail
                    if label:
                        s["label"] = label
                    w = (getattr(self, "place", None) or {}).get(sid)
                    if w:
                        s["where"] = w
                    s["progress"] = progress
            steps = [dict(s) for s in self.steps]
        self.send(type="checklist", kind="checklist", steps=steps)

    def say_line(self, rec, update=False):
        """One line of the live transcript."""
        d = {"who": rec["who"], "name": self.name if rec["who"] == "patient" else "Therapist", "text": rec.get("text", ""),
             "t": rec.get("t"), "rid": rec.get("rid"), "via": rec.get("via"), "affect": rec.get("affect"),
             "interrupted": rec.get("interrupted"), "heard": rec.get("heard"), "picture": rec.get("picture"), "update": update}
        self.ctx.telemetry("transcript", {k: v for k, v in d.items() if v is not None})

    # ---------------------------------------------------------------- models
    def mind_budget(self, torch):
        """GB of the GPU the patient's mind may take: what the voice, the face and Whisper here leave, with a margin."""
        if self.device != "cuda":
            return None
        mc = getattr(self, "mind_card", None)
        if mc is not None and (mc.get("where") == "remote" or getattr(self, "mind_gpu", None) is not None):
            fr = mc.get("free_gb") if mc.get("free_gb") is not None else mc.get("gb")    # a card of its own: what is free on it
            return round(max(1.5, float(fr or 0) - 0.8), 1)
        rh = getattr(self, "remote_hello", None)
        if rh and rh.get("gpus"):                                # the second worker's largest card, all of it
            return round(max(1.5, max(g["gb"] for g in rh["gpus"]) - 0.8), 1)
        if getattr(self, "mind_gpu", None) is not None:          # a card of its own
            return round(max(1.5, torch.cuda.get_device_properties(self.mind_gpu).total_memory / 1e9 - 0.8), 1)
        gb = torch.cuda.get_device_properties(torch.cuda.current_device()).total_memory / 1e9
        if getattr(self, "_free0", None) is None:                # what other programs leave, once, before we load anything
            try:
                self._free0 = torch.cuda.mem_get_info(torch.cuda.current_device())[0] / 1e9
            except Exception:
                self._free0 = gb
        gb = min(gb, self._free0 + 0.3)
        other = 0.6 + 0.7                                        # Kokoro, the CUDA context, and room for the browser on this PC
        if self.face_mode and self.find_photo() is not None:
            other += self.face_gb()                              # the face (Ditto or MuseTalk), as measured
        stt = str(self.ctx.params.get("stt") or "").lower()
        if not stt.startswith("in the browser"):
            other += 1.0 if ("small" in stt or (self.find_photo() is not None and gb < 12)) else 1.8
        return round(max(1.5, gb - other - 0.8), 1)

    def find_mind_worker(self):
        """The second worker's mind block (node 'mind'), linked, when this session wants it and it is on another
        machine: its hello ({host, gpus}). Otherwise None, and a mind block that is running is told it is not needed."""
        ctx = self.ctx
        node = str(ctx.params.get("mind_node") or "mind")
        self.peer_link = None
        if not hasattr(ctx, "peer") or not hasattr(ctx, "peers"):
            return None
        try:
            ps = [p for p in (ctx.peers() or []) if str(p.get("node")) == node]
        except Exception as e:  # noqa: BLE001
            ctx.log("GPUs: the other blocks of the run cannot be seen (%s)" % str(e)[:160])
            return None
        if not ps:
            if getattr(self, "gpu_mode", "") == "Several workers":
                ctx.log("GPUs: several workers chosen, but this flow has no 'Virtual patient mind' block (node '%s'): one GPU" % node)
            return None
        st = str(ps[0].get("status") or "")
        if st not in ("assigned", "starting", "running"):
            if self._want_remote:
                ctx.log("GPUs: the patient's mind block is %s (no second worker free for it): %s" % (st or "waiting", self.gpu_mode))
            return None
        try:
            self.check("worker", "doing", "linking to the second worker")
            link = ctx.peer(node, timeout=150)
            hello = link.recv(timeout=90)
        except Exception as e:  # noqa: BLE001
            ctx.log("GPUs: no link to the patient's mind block (%s): %s" % (str(e)[:200], self.gpu_mode))
            return None
        import socket
        why = None
        if not isinstance(hello, dict):
            why = "it did not answer"
        elif not self._want_remote:
            why = "%s chosen" % self.gpu_mode.lower()
        elif hello.get("host") == socket.gethostname():
            why = "it runs on this same machine"
        elif not hello.get("gpus"):
            why = "its worker has no NVIDIA GPU"
        if why:
            ctx.log("GPUs: the patient's mind block is not used (%s): %s" % (why, self.gpu_mode))
            try:
                link.send({"op": "bye", "why": why})
                link.close()
            except Exception:
                pass
            return None
        self.peer_link = link
        return hello

    def mind_ready(self):
        """Waits for the patient's mind; a model that cannot load is replaced by Qwen3-VL 2B (said in the call)."""
        if getattr(self, "_mind_ok", True):
            return
        try:
            self.llm.wait()
        except Exception as e:  # noqa: BLE001
            first = getattr(self.llm, "model", "?")
            if first == "Qwen3-VL 2B Instruct" or not getattr(self, "_mind_make", None):
                raise
            why = str(e)
            why = ("no access yet on Hugging Face (gated model: ask for access on its page)" if "gated" in why.lower()
                   else why.split(" | ")[-1][:160])
            self.ctx.log("Patient's mind: %s could not load (%s): Qwen3-VL 2B Instruct instead" % (first, why))
            self.send(type="error", text="%s could not load (%s): the patient uses Qwen3-VL 2B Instruct." % (first, why))
            self.check("mind", "doing", "Qwen3-VL 2B (%s could not load)" % first, label="Patient's mind (Qwen3-VL 2B Instruct)")
            if getattr(self, "remote_hello", None):    # the second worker's model failed: the fallback runs here
                self.remote_hello = None
                self.ctx.log("GPUs: the patient's mind comes back to this worker (one GPU)")
                self.gpu_mode = "One GPU"
                if getattr(self, "place", None):
                    self.place["mind"] = self.place.get("voice")
            self.llm = self._mind_make("Qwen3-VL 2B Instruct", True)
            self.llm.wait()
        self._mind_ok = True

    def pick_model(self, torch):
        want = str(self.ctx.params.get("local_model") or "Auto")
        if want.startswith("Other"):
            return str(self.ctx.params.get("local_repo") or "").strip()
        if not want.startswith("Auto"):
            return want
        b = self.mind_budget(torch)
        if b is None:
            return "Qwen3-VL 2B Instruct"
        # never in 4 bits (the patient's replies get worse), and 16 bits first: full quality and the fastest replies
        # (8 bits on the fly saves memory but writes more slowly). In 16 bits: 8B about 18.5 GB, 4B about 10 GB, 2B about 5.3 GB;
        # below that the 2B in 8 bits (about 3.4 GB)
        # quantised on the fly when it does not fit in 16 bits: the larger model in 8 bits first (8B about 10.6 GB,
        # 4B about 5.9 GB), then the 4B in 4 bits (about 3.8 GB), else the 2B (16, 8 or 4 bits, whichever fits)
        if self.ctx.params.get("auto_quant", True) in (False, "false", "0", 0):     # 16 bits only
            return "Qwen3-VL 8B Instruct" if b >= 18.5 else "Qwen3-VL 4B Instruct" if b >= 10.0 else "Qwen3-VL 2B Instruct"
        return ("Qwen3-VL 8B Instruct" if b >= 18.5 else "Qwen3-VL 4B Instruct" if b >= 5.4 else "Qwen3-VL 2B Instruct")

    # the weights in 16 bits (GB): how much each model needs at 16, 8 and 4 bits (4 bits: the vision part stays 16)
    SIZES16 = {"Qwen3-VL 2B Instruct": 4.3, "Qwen3-VL 4B Instruct": 8.9, "Qwen3-VL 8B Instruct": 17.5,
               "Qwen2.5-VL 3B Instruct": 7.5, "Qwen2.5-VL 7B Instruct": 16.6, "LFM2.5-VL 3B": 6.2, "InternVL3 2B": 4.2,
               "Qwen3.5 4B": 9.3, "Gemma 3 4B": 8.6, "Gemma 4 E2B": 10.0, "Gemma 4 E4B": 16.0,
               "MiniCPM-V 4.7 1B": 3.2, "Qwen3.5 2B": 4.6, "Qwen3.5 0.8B": 1.9, "LFM2.5-VL 1.6B": 3.3, "LFM2.5-VL 450M": 0.9, "MiniCPM-V 4.7 35B-A3B": 72.0}

    def model_gb(self, model, aq):
        """The least GPU memory this model can run in (GB): 4 bits with auto-quantisation, else 16."""
        w = self.SIZES16.get(model)
        if w is None:
            return None
        return round(0.55 * w + 0.5, 1) if aq else round(1.08 * w + 0.5, 1)      # 8 bits at the least: 4 bits write far too slowly here

    def fit_or_shrink(self, torch, want, aq):
        """One GPU for everything: when the model cannot fit next to the photo face even at its smallest, everything
        would overflow into system memory (minutes per reply). Then Qwen3-VL 2B, and if that cannot fit either, the
        3D avatar instead of the photo face (said in the call)."""
        if getattr(self, "remote_hello", None) or getattr(self, "mind_gpu", None) is not None or self.device != "cuda":
            return want
        if not (self.face_mode and self.find_photo() is not None):
            return want
        b = self.mind_budget(torch) or 0
        # Windows workers: the fast 4-bit path does not load there and the 8-bit one writes about a piece a second once
        # the conversation grows, so there a model must fit in 16 bits
        need = self.model_gb(want, aq and os.name != "nt")
        if need is None or need <= b + 0.3:
            return want
        gpu = re.sub(r"^NVIDIA\s+(GeForce\s+)?", "", torch.cuda.get_device_name(torch.cuda.current_device()))
        # smaller models, largest first: one that fits in 16 bits (fast) before one that needs 8 bits (slow on some workers)
        ladder = ["Qwen3-VL 2B Instruct", "Qwen3.5 0.8B", "LFM2.5-VL 450M"]
        small, n2 = ladder[0], self.model_gb(ladder[0], aq)
        for cand in ladder:
            if cand != want and self.model_gb(cand, False) <= b + 0.3:
                small, n2 = cand, self.model_gb(cand, False)
                break
        else:
            for cand in ladder:
                if cand != want and aq and self.model_gb(cand, True) <= b + 0.3:
                    small, n2 = cand, self.model_gb(cand, True)
                    break
        if want != small and n2 <= b + 0.3:
            msg = ("%s needs about %.1f GB and the %s has %.1f GB left next to the photo face: the patient uses %s instead, "
                   "a smaller model with simpler replies (a second worker or a larger GPU runs %s)." % (want, need, gpu, b, small, want))
            self.force16 = self.model_gb(small, False) <= b + 0.3
            self.ctx.log("Fit: " + msg)
            self.send(type="error", text=msg)
            return small
        self.face_mode = False
        if getattr(self, "place", None):
            self.place["face"] = "your browser (3D avatar)"
        nb = self.mind_budget(torch) or 0
        msg = ("%s needs about %.1f GB and the %s has only %.1f GB left next to the photo face, so the replies would take "
               "minutes: the 3D avatar is used instead (%.1f GB for the patient's mind). With a second worker or a larger GPU "
               "the photo face comes back." % (want, need, gpu, b, nb))
        self.ctx.log("Fit: " + msg)
        self.send(type="error", text=msg)
        self.check("face", "doing", "3D avatar (not enough GPU memory for the photo face and the model together)")
        return want

    def face_gb(self):
        """GPU memory of the photo face (GB): the driven face (Ditto) measured 1.8 GB on an RTX 3070, MuseTalk about 3."""
        f = str(self.ctx.params.get("face") or "").lower()
        if "flashhead" in f:
            return 5.5                                           # FlashHead Lite, measured on an RTX 3070
        return 3.0 if "musetalk" in f else 2.1

    def face_need(self):
        """GB the face, the voice and Whisper take on the face's card."""
        need = 0.6 + 0.7                                         # Kokoro, the CUDA context
        if self.face_mode and self.find_photo() is not None:
            need += self.face_gb()
        stt = str(self.ctx.params.get("stt") or "").lower()
        if not stt.startswith("in the browser"):
            need += 1.0 if "small" in stt else 1.8
        return need

    def plan_gpus(self, here, there, mode):
        """(face card, mind card) from the cards measured here and on the second worker. In order: a face card that
        draws close to the best here; the largest model the mind's card holds; how fast it writes (memory speed, less
        when it shares the face's card); a card of its own; this worker before the other."""
        M = self.ctx.parts["mind"]
        aq = self.ctx.params.get("auto_quant", True) not in (False, "false", "0", 0)
        need = self.face_need()

        def tier(b):
            if aq:
                return 3 if b >= 10.6 else 2 if b >= 3.8 else 1 if b >= 1.5 else 0
            return 3 if b >= 18.5 else 2 if b >= 10.0 else 1 if b >= 5.3 else 0

        def free(g):
            return float(g.get("free_gb") if g.get("free_gb") is not None else g.get("gb") or 0)
        best_face = max(M.face_speed(g) for g in here)
        faces = [g for g in here if free(g) >= need] or here
        if mode == "Several workers" and there:
            minds = there
        elif mode == "Auto":
            minds = here + there
        else:
            minds = here
        best = None
        for f in faces:
            fs = M.face_speed(f)
            for m in minds:
                same = m is f
                if mode == "One GPU" and not same:
                    continue
                if mode == "Several GPUs" and same and len(here) > 1:
                    continue
                b = free(m) - (need if same else 0.0) - 0.8
                speed = float(m.get("mem_gbps") or 200) * (0.6 if same else 1.0)
                score = (fs >= 0.75 * best_face, tier(b), round(speed / 50.0), not same, m.get("where") == "here", fs, b)
                if best is None or score > best[0]:
                    best = (score, f, m)
        if best is None:                                     # nothing allowed: the fastest card for everything
            f = max(here, key=M.face_speed)
            return f, f
        return best[1], best[2]

    def load(self):
        import numpy as np  # noqa: F401
        import torch
        ctx = self.ctx
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.dtype = torch.float16 if self.device == "cuda" else torch.float32
        self.mind_gpu = None
        self.mind_card = None
        n_gpu = torch.cuda.device_count() if self.device == "cuda" else 0
        # GPUs: every card is measured (memory free, compute, memory speed, its link to the CPU), here and on the
        # second worker; the face and the voice go to the card here that draws the face fastest, the patient's mind
        # to the card where the best model fits and writes fastest (another card here, a card of the second worker,
        # or the face's own card). The setting limits where the mind may go: One GPU = with the face; Several GPUs =
        # another card here; Several workers = the other worker; Auto = wherever it does best
        mode = str(ctx.params.get("gpus") or "Auto")
        if ctx.params.get("multi_gpu", True) in (False, "false", "0", 0) and mode.startswith("Auto"):
            mode = "One GPU"                       # the earlier on/off setting, off
        mode = ("Auto" if mode.startswith("Auto") else "Several workers" if mode.startswith("Several workers")
                else "Several GPUs" if mode.startswith("Several GPUs") else "One GPU")
        if mode == "Several GPUs" and n_gpu < 2:
            ctx.log("GPUs: this worker has %d GPU: one GPU instead" % n_gpu)
        self._want_remote = mode in ("Auto", "Several workers") and n_gpu > 0
        self.gpu_mode = "One GPU"
        if self.device == "cpu":
            why = ""
            try:
                torch.cuda.init()
            except Exception as e:
                why = str(e).splitlines()[0][:300]
            smi = ""
            try:
                import subprocess
                smi = subprocess.run(["nvidia-smi", "--query-gpu=name,driver_version,compute_cap", "--format=csv,noheader"],
                                     capture_output=True, text=True, timeout=30).stdout.strip() or "(no output)"
            except Exception as e:
                smi = "nvidia-smi: %s" % e
            ctx.log("GPU check: CUDA build %s, devices %d; init: %s; nvidia-smi: %s" % (torch.version.cuda, torch.cuda.device_count(), why or "ok", smi))
            msg = ("This session cannot run on this worker: it has no NVIDIA GPU that EsaSim can use (the patient's face and "
                   "mind need one). Choose a worker with an NVIDIA GPU in the run panel and start again.")
            self.check("worker", "error", "no NVIDIA GPU here")
            self.send(type="error", text=msg)
            raise RuntimeError(msg)
        M = ctx.parts["mind"]
        self.check("worker", "doing", "measuring the GPUs")
        here = []
        for i in range(n_gpu):
            try:
                g = M.gpu_bench(i)
            except Exception as e:  # noqa: BLE001
                p = torch.cuda.get_device_properties(i)
                g = {"index": i, "name": p.name, "gb": round(p.total_memory / 1e9, 1), "bench_error": str(e)[:120]}
            g["where"] = "here"
            here.append(g)
        self.remote_hello = self.find_mind_worker() if self._want_remote else None
        there = [dict(g, where="remote") for g in ((self.remote_hello or {}).get("gpus") or [])]
        face, mind = self.plan_gpus(here, there, mode)
        face_gpu = face["index"]
        host = (self.remote_hello or {}).get("host", "the other worker")
        if mind["where"] == "remote":
            self.mind_card = mind
            self.gpu_mode = "Several workers"
        else:
            if self.remote_hello:                    # linked, but the mind does better here: the other worker ends
                ctx.log("GPUs: the patient's mind does better on this worker than on %s: that worker is not used" % host)
                try:
                    self.peer_link.send({"op": "bye", "why": "the session found a better card for the patient's mind"})
                    self.peer_link.close()
                except Exception:
                    pass
                self.remote_hello, self.peer_link = None, None
            if mind["index"] != face_gpu:
                self.mind_gpu, self.mind_card = mind["index"], mind
                self.gpu_mode = "Several GPUs on this worker"
        if n_gpu > 1:
            torch.cuda.set_device(face_gpu)
            import threading as _th                      # CUDA's current card is per thread: new threads start on the face's card too
            if not getattr(_th.Thread, "_esasim_dev", None):
                _run0 = _th.Thread.run

                def _run_on_dev(th, _d=face_gpu, _r=_run0):
                    try:
                        torch.cuda.set_device(_d)
                    except Exception:  # noqa: BLE001
                        pass
                    return _r(th)
                _th.Thread.run = _run_on_dev
                _th.Thread._esasim_dev = face_gpu

        def card(g):
            s = "%s · %.0f GB" % (re.sub(r"^NVIDIA\s+(GeForce\s+)?", "", str(g.get("name") or "GPU")), float(g.get("gb") or 0))
            return s + (" on %s" % host if g.get("where") == "remote" else (" (GPU %d)" % g["index"] if n_gpu > 1 else ""))

        def meas(g):
            if g.get("tflops") is None:
                return "%s: not measured%s" % (card(g), (" (%s)" % g["bench_error"]) if g.get("bench_error") else "")
            return "%s: %.1f GB free, %.1f TFLOPS, memory %d GB/s, link to the CPU %.1f GB/s" % (
                card(g), float(g.get("free_gb") or 0), float(g["tflops"]), int(g.get("mem_gbps") or 0), float(g.get("pcie_gbps") or 0))
        ctx.log("GPUs measured: " + "; ".join(meas(g) for g in here + there))
        import socket as _so
        me_host = os.environ.get("ESASIM_WORKER_NAME") or _so.gethostname()      # the worker's name in EsaSim
        host = (self.remote_hello or {}).get("worker") or host

        def at(g):
            return "%s · %s" % (host if g.get("where") == "remote" else me_host, card(g).split(" on ")[0])
        stt_where = "your browser (your computer's GPU)" if str(ctx.params.get("stt") or "").lower().startswith("in the browser") else at(face)
        self.place = {"voice": at(face), "face": at(face), "stt": stt_where, "mind": at(mind), "warm": None}
        where = ("%s (face, voice) + %s (patient's mind)" % (card(face), card(mind))) if mind is not face else "%s (face, voice and the patient's mind)" % card(face)
        ctx.log("Device: %s (torch %s)" % (where, torch.__version__))
        ctx.log("GPUs: %s (%s)" % (self.gpu_mode, "chosen by measure" if mode == "Auto" else "%s chosen; the best cards within it" % mode))
        self.check("worker", "done", where)
        if self.face_mode and face.get("pcie_gbps") is not None and float(face["pcie_gbps"]) < 2.0:
            msg = ("This session was placed on %s, whose graphics cards cannot draw the patient's face in real time (their link to the "
                   "processor is %.1f GB/s; a normal card has 10 or more): the lips will not move. End the session, and in the run panel "
                   "put the Session block on the worker with the RTX card." % (me_host, float(face["pcie_gbps"])))
            ctx.log("Placement: " + msg)
            self.send(type="error", text=msg)
        if there and any(g.get("tflops") is not None for g in there):
            fr, fh = max(M.face_speed(g) for g in there), M.face_speed(face)
            if fr > 1.5 * fh:                           # the face would do better on the other worker: say so
                g = max(there, key=M.face_speed)
                ctx.log("GPUs: the face would be about %.1f times faster on %s, but this session block runs here: "
                        "run the session block on %s for a smoother face" % (fr / max(1e-6, fh), card(g), host))
        if self.local:                          # the model loads in its own process while the speech models load here
            want = self.pick_model(torch)
            self.check("mind", "doing", "starting", label="Patient's mind (%s)" % want)

            def on_status(m):
                if m.get("step") == "download":
                    pr = m.get("progress")
                    txt = re.sub(r"^downloading \S+: ", "downloading ", str(m.get("status") or ""))
                    self.check("mind", "doing", txt if pr is None or pr < 1 else "downloaded", progress=pr)
                elif m.get("step") == "load":
                    pr = m.get("progress")
                    self.check("mind", "doing", str(m.get("status") or "loading"), progress=pr if isinstance(pr, (int, float)) else None)
            tok_env = ctx.params.get("hf_token_env")
            aq = ctx.params.get("auto_quant", True) not in (False, "false", "0", 0)
            if tok_env and os.environ.get(tok_env):
                os.environ.setdefault("HF_TOKEN", os.environ[tok_env])   # gated models, and Hugging Face's higher rate limits
                ctx.log("Hugging Face token: from %s" % ("your profile" if ctx.params.get("hf_token_from") == "profile" else "the block"))
            def make(model, here=False):
                if self.remote_hello and not here:
                    return ctx.parts["mind"].Remote(self.peer_link, self.remote_hello, model, log=ctx.log,
                                                    max_tokens=int(ctx.params.get("max_tokens") or 220), on_status=on_status,
                                                    quant="auto8" if aq else "16", vram_gb=self.mind_budget(torch),
                                                    gpu=(self.mind_card or {}).get("index"))
                return ctx.parts["mind"].Client(model=model, device="cuda" if self.device == "cuda" else "cpu", log=ctx.log,
                                                token=os.environ.get(tok_env) if tok_env else None,
                                                max_tokens=int(ctx.params.get("max_tokens") or 220), wait=False, on_status=on_status,
                                                quant="16" if getattr(self, "force16", False) else ("auto8" if aq else "16"),
                                                vram_gb=self.mind_budget(torch), gpu=self.mind_gpu)
            self._mind_make, self._mind_ok = make, False
            want = self.fit_or_shrink(torch, want, aq)
            self.check("mind", "doing", "starting", label="Patient's mind (%s)" % want)
            self.llm = make(want)
            ctx.log("Patient's mind: %s, within %s GB of the GPU (%s)" % (want, self.mind_budget(torch),
                    "16 bits if it fits, else quantised on the fly to 8 (never 4: far too slow here)" if aq else "16 bits: auto-quantisation is off"))
        else:
            self.llm = ctx.llm
            self.check("mind", "done", "the LLM block (%s)" % getattr(self.llm, "model", "?"), label="Patient's mind (LLM block)")
        t = time.time()
        self.photo = self.find_photo() if self.face_mode and self.device == "cuda" else None
        stt = str(ctx.params.get("stt") or "")
        if stt.lower().startswith("in the browser"):
            self.check("stt", "done", "in your browser (only text comes here)")
        else:
            self.check("stt", "doing", "loading")
            big = "small" not in stt.lower()
            stop = self.download_watch("stt", "Whisper", ["openai/whisper-large-v3-turbo" if big else "openai/whisper-small"], 1.6 if big else 1.0)
            try:
                self.load_stt()
            finally:
                stop()
            self.check("stt", "done", self.stt_repo.split("/")[-1])
        t = time.time()
        self.check("voice", "doing", "loading")
        from kokoro import KModel, KPipeline
        stop = self.download_watch("voice", "Kokoro", ["hexgrad/Kokoro-82M"], 0.33)
        try:
            self.kmodel = KModel(repo_id="hexgrad/Kokoro-82M").to(self.device).eval()
            self.kpipe = KPipeline(lang_code=self.voice[0], repo_id="hexgrad/Kokoro-82M", model=self.kmodel)
        finally:
            stop()
        ctx.log("Voice: Kokoro %s ready in %.1f s" % (self.voice, time.time() - t))
        try:
            import lameenc  # noqa: F401
            self.mp3 = True
        except Exception:
            self.mp3 = False
            ctx.log("lameenc is missing: the voice goes out as WAV (more data).")
        self.check("voice", "done", "Kokoro · %s" % self.voice)
        self.load_face()
        # warm up both on the GPU, so the first turn is as fast as the others
        self.check("warm", "doing", "speech models")
        if self.whisper is not None:             # the browser listens: no Whisper here
            self.transcribe(np_zeros(16000))
        self.speak_audio("Hello.")
        if self.local:
            self.mind_ready()
            i = getattr(self.llm, "_info", {}) or {}
            self.check("mind", "done", "%s on %s (%s)" % (self.llm.model, i.get("device", "?"), i.get("dtype", "?")))
            self.check("warm", "doing", "the patient's mind")
            try:                                  # the first reply compiles kernels: do it now, not in front of the trainee
                self.llm.chat([{"role": "user", "content": "Hello."}], system="Answer with one word.", max_tokens=4, temperature=0)
            except Exception as e:
                ctx.log("Warm-up of the model: %s" % e)
        self.check("warm", "done")
        release_ram(ctx)                         # Kokoro and the face went through the RAM on their way to the GPU
        if self.device == "cuda":
            free, total = torch.cuda.mem_get_info()
            ctx.log("GPU memory: %.1f of %.1f GB free with everything loaded%s" % (free / 1e9, total / 1e9,
                    " (very little: replies may be slow; a larger GPU or an LLM block for the mind helps)" if free < 1.0e9 else ""))
            if free < 1.0e9 and not getattr(self, "remote_hello", None) and getattr(self, "mind_gpu", None) is None:
                self.send(type="error", text=("The GPU is nearly full (%.1f GB free): when the browser on that PC needs more, everything slows down "
                                              "a lot. A smaller model (Qwen3-VL 2B), a second GPU or a second worker helps.") % (free / 1e9))
        self.check("ready", "done", "%s is in the call" % self.name)

    def find_photo(self):
        """The patient's photo among the files wired to Photos (avatar/photo/<name>.png or .jpg), or None."""
        try:
            files = list(self.ctx.inputs["photos"] or [])
        except Exception:  # noqa: BLE001
            files = []
        want = [self.name.lower(), self.name.split(",")[0].strip().lower()]
        for f in files:
            stem, ext = os.path.splitext(os.path.basename(f.name))
            if stem.lower() in want and ext.lower() in (".png", ".jpg", ".jpeg", ".webp"):
                return f
        if files:
            self.ctx.log("No photo for %s among %s: the 3D avatar is used." % (self.name, ", ".join(os.path.basename(f.name) for f in files)))
        return None

    def load_face(self):
        """MuseTalk and the patient's photo: the face that speaks in the call (or the 3D avatar when it cannot)."""
        ctx = self.ctx
        if self.photo is None:
            self.check("face", "done", "3D avatar (in your browser)" if not self.face_mode or self.device == "cuda" else "3D avatar (no GPU for a photo face)")
            return
        t = time.time()
        driven = "musetalk" not in str(ctx.params.get("face") or "").lower()
        self.driven = driven
        flash = "flashhead" in str(ctx.params.get("face") or "").lower()
        self.flash = flash
        fname = "FlashHead Lite" if flash else "Ditto + our motion"
        self.check("face", "doing", "loading FlashHead Lite" if flash else ("loading the driven face (Ditto)" if driven else "loading MuseTalk"))
        try:
            import base64 as b64m
            import cv2
            import numpy as np
            T = ctx.parts["talk"]
            img = cv2.imdecode(np.fromfile(self.photo.path, np.uint8), cv2.IMREAD_COLOR)
            H, W = img.shape[:2]
            sc = min(1.0, 1100.0 / max(H, W))
            if sc < 1:
                img = cv2.resize(img, (int(W * sc) // 2 * 2, int(H * sc) // 2 * 2), interpolation=cv2.INTER_AREA)
            self.T = T
            rel = getattr(self.photo, "rel", None) or ("avatar/photo/" + os.path.basename(self.photo.name))
            if driven:
                if flash:
                    self.talker = ctx.parts["flash"].FlashFace(device="cuda", log=ctx.log, token=ctx.params.get("hf_token") or None,
                                                               progress=lambda s_: self.check("face", "doing", s_))
                else:
                    stop = self.download_watch("face", "Ditto", ["digital-avatar/ditto-talkinghead"], 2.0)
                    try:
                        self.talker = ctx.parts["drive"].DrivenFace(device="cuda", log=ctx.log, max_size=768, steps=10, motion=0.8,
                                                                       expressive=float(ctx.params.get("emotion_strength") if ctx.params.get("emotion_strength") not in (None, "") else 1.6))
                    finally:
                        stop()
                self.check("face", "doing", "finding the part of the photo that moves")
                self.face = self.talker.prepare(img)
                if self.local and hasattr(getattr(self, "llm", None), "wait"):
                    self.check("face", "doing", "waiting for the patient's mind, then measuring the face's speed")
                    try:
                        self.mind_ready()              # loading (and quantising) the model slows the GPU: measure after
                    except Exception:  # noqa: BLE001  (the mind's own error is reported where it is waited for)
                        pass
                t1 = time.time()
                if flash:                                  # its first sentence is slow (the GPU's memory settles): not measured
                    self.talker.speak(self.face, np.zeros(2 * 16000, np.float32))
                    t1 = time.time()
                made = len(self.talker.speak(self.face, np.zeros(4 * 16000, np.float32)) or [])
                cap = made / max(1e-3, time.time() - t1)
                if flash:
                    cap = float((self.talker.stats or {}).get("rate") or cap)
                self.face_fps = 25
                ctx.log("Face: the driven face makes %.1f frames a second on this GPU (25 needed for real time) %s" % (cap, self.talker.stats))
                if cap < 20 and hasattr(self.talker, "skip"):
                    self.talker.skip = 2               # draw every 2nd frame, shown twice: about twice as fast
                    t1 = time.time()
                    made = len(self.talker.speak(self.face, np.zeros(4 * 16000, np.float32)) or [])
                    cap = made / max(1e-3, time.time() - t1)
                    ctx.log("Face: drawing every 2nd frame: %.1f frames a second %s" % (cap, self.talker.stats))
                    if cap < 19:
                        self.talker.skip = 3           # every 3rd frame, the two between blended
                        t1 = time.time()
                        made = len(self.talker.speak(self.face, np.zeros(4 * 16000, np.float32)) or [])
                        cap = made / max(1e-3, time.time() - t1)
                        ctx.log("Face: drawing every 3rd frame: %.1f frames a second %s" % (cap, self.talker.stats))
                self.face_cap = cap
                self.face_first = float((self.talker.stats or {}).get("first_s") or 2.5)
                m = self.face
                ctx.telemetry("patient", {"type": "face", "kind": "face", "photo": rel.replace("\\", "/"), "name": os.path.basename(self.photo.name),
                                          "size": m["size"], "region": m["region"], "box": m["box"], "fps": 25, "driven": True, "t": time.time()})
                self.check("face", "doing", "making the listening loop")
                sk = getattr(self.talker, "skip", 1)
                if sk > 1:
                    self.talker.skip = 1                   # the listening loop is made once: every frame drawn
                try:
                    loop = self.talker.idle(m, seconds=6.0)
                finally:
                    if sk > 1:
                        self.talker.skip = sk
                n = int(np.ceil(len(loop) / 25.0))
                whole = b64m.b64encode(T.Talker.webm(loop, 25, 250, max_bytes=700000)).decode("ascii")
                part = 50000                           # one video, sent in parts (a telemetry item is at most 60 KB)
                parts = int(np.ceil(len(whole) / float(part)))
                for j in range(parts):
                    ctx.telemetry("patient", {"type": "idle", "kind": "idle%d" % j, "i": j, "n": parts, "one": True,
                                              "video": whole[j * part:(j + 1) * part], "t": time.time()})
                n = len(loop) // 25
                ctx.log("Face: %s ready in %.1f s (region %s of %dx%d; listening loop %d s)" % (
                    os.path.basename(self.photo.name), time.time() - t, m["region"], m["size"][0], m["size"][1], n))
                self.check("face", "done", "photo, the whole face lives (%s) · %.0f frames/s here" % (fname, cap))
                return
            stop = self.download_watch("face", "MuseTalk", ["TMElyralab/MuseTalk", "stabilityai/sd-vae-ft-mse", "madebyollin/taesd", "openai/whisper-tiny"], 3.6)
            try:
                self.talker = T.Talker(device="cuda", log=ctx.log, decoder="tiny")      # about 3x real time on an RTX 3070
            finally:
                stop()
            self.face = self.talker.prepare(img)
            self.check("face", "doing", "warming up")
            self.talker.speak(self.face, np.zeros(16000, np.float32))
            t = time.time()                                       # how fast this GPU makes the face: its frame rate
            made = len(self.talker.speak(self.face, np.zeros(32000, np.float32)) or [])
            cap = made / max(1e-3, time.time() - t)
            self.face_fps = 25 if cap >= 40 else 20 if cap >= 28 else 15
            ctx.log("Face: %.0f frames a second on this GPU: the lips move at %d fps" % (cap, self.face_fps))
            m = self.face
            ctx.telemetry("patient", {"type": "face", "kind": "face", "photo": rel.replace("\\", "/"), "name": os.path.basename(self.photo.name),
                                      "size": m["size"], "region": m["region"], "box": m["box"], "fps": 25, "t": time.time()})
            ctx.log("Face: %s ready in %.1f s (region %s of %dx%d)" % (os.path.basename(self.photo.name), time.time() - t, m["region"], m["size"][0], m["size"][1]))
            self.check("face", "done", "photo, lips by MuseTalk 1.5")
        except Exception as e:  # noqa: BLE001
            import traceback
            ctx.log("The photo face could not load (%s): the 3D avatar is used.\n%s" % (e, traceback.format_exc()[-1200:]))
            self.talker = self.face = None
            try:
                import torch
                torch.cuda.empty_cache()
            except Exception:  # noqa: BLE001
                pass
            self.check("face", "done", "3D avatar (the photo face did not load: %s)" % str(e).splitlines()[0][:120])

    _stt_lock = threading.Lock()

    def load_stt(self):
        with self._stt_lock:                     # once, even when asked from two threads
            if getattr(self, "whisper", None) is not None:
                return
            self._load_stt()

    def _load_stt(self):
        import torch
        from transformers import WhisperForConditionalGeneration, WhisperProcessor
        ctx, t = self.ctx, time.time()
        stt = str(ctx.params.get("stt") or "")
        repo = "openai/whisper-small" if "small" in stt.lower() or stt.lower().startswith("in the browser") else "openai/whisper-large-v3-turbo"
        if self.photo is not None and "small" not in repo and self.device == "cuda" and torch.cuda.get_device_properties(0).total_memory < 12e9:
            repo = "openai/whisper-small"      # room on the GPU for the face (MuseTalk)
            ctx.log("Speech to text: Whisper small, to leave room on this GPU for the patient's face.")
        self.proc = WhisperProcessor.from_pretrained(repo)
        self.whisper = WhisperForConditionalGeneration.from_pretrained(repo, torch_dtype=self.dtype).to(self.device).eval()
        self.stt_repo = repo
        ctx.log("Speech to text: %s ready in %.1f s" % (repo, time.time() - t))

    def transcribe(self, pcm16k):
        import torch
        if self.whisper is None:                 # the browser was to listen, but sound came: Whisper here after all
            self.ctx.log("Speech to text: the call sends sound (no speech recognition in that browser): loading Whisper here")
            self.load_stt()
        feats = self.proc(pcm16k, sampling_rate=16000, return_tensors="pt").input_features.to(self.device, self.dtype)
        with torch.inference_mode():
            ids = self.whisper.generate(feats, language=self.lang["code"], task="transcribe", max_new_tokens=160)
        return self.proc.batch_decode(ids, skip_special_tokens=True)[0].strip()

    def speak_audio(self, text):
        import numpy as np
        chunks = []
        # pitch without a pitch shifter (that sounded robotic): Kokoro speaks 1/r slower, then the sound is resampled
        # r times faster, so the pace is the same and the voice sits a little higher
        r = 2.0 ** (float(getattr(self, "pitch", 0) or 0) / 12.0)
        for res in self.kpipe(text, voice=self.voice, speed=self.speed / r, split_pattern=None):
            a = res.audio if hasattr(res, "audio") else res[2]
            if a is not None:
                chunks.append(a.detach().float().cpu().numpy() if hasattr(a, "detach") else np.asarray(a, np.float32))
        out = np.concatenate(chunks) if chunks else np.zeros(0, np.float32)
        if abs(r - 1.0) > 1e-3 and len(out) > 2400:
            try:
                import librosa
                out = librosa.resample(out.astype(np.float32), orig_sr=int(round(24000 * r)), target_sr=24000, res_type="soxr_hq").astype(np.float32)
            except Exception as e:  # noqa: BLE001
                n = int(len(out) / r)
                out = np.interp(np.arange(n) * r, np.arange(len(out)), out).astype(np.float32)
                if not getattr(self, "_pitch_warned", False):
                    self._pitch_warned = True
                    self.ctx.log("Voice: pitch by plain resampling (%s)" % e)
        return out

    def encode(self, audio):
        """24 kHz float audio -> [(bytes, seconds, mime)] pieces small enough for one live item (< 60 KB as base64)."""
        import io
        import wave
        import numpy as np
        a = np.clip(np.nan_to_num(audio), -1, 1)
        peak = float(np.abs(a).max()) if a.size else 0
        if peak > 0:
            a = a * min(4.0, 0.9 / peak)
        i16 = (a * 32767).astype(np.int16)
        out = []
        if self.mp3:
            import lameenc
            step = 24000 * 6                                        # 6 s at 40 kb/s: about 30 KB, 40 KB as base64
            for k in range(0, len(i16), step):
                e = lameenc.Encoder()
                e.set_bit_rate(40); e.set_in_sample_rate(24000); e.set_channels(1); e.set_quality(2)
                part = i16[k:k + step]
                out.append((bytes(e.encode(part.tobytes()) + e.flush()), len(part) / 24000.0, "audio/mpeg"))
        else:
            x = i16[::3] if len(i16) else i16                    # 8 kHz WAV pieces of 1.5 s (24 KB)
            step = 8000 * 3 // 2
            for k in range(0, len(x), step):
                part = x[k:k + step]
                b = io.BytesIO()
                w = wave.open(b, "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(8000); w.writeframes(part.tobytes()); w.close()
                out.append((b.getvalue(), len(part) / 8000.0, "audio/wav"))
        return out

    # ---------------------------------------------------------------- turns
    def user_turn(self, text, via, image=None, t_end=None, stt_s=None):
        """A turn of the trainee: cancels the reply being made (merging with the turn it answered if nothing of it was
        heard), then asks for a new reply. A bare fragment ("I", "and", "um") is the start of a sentence: it waits
        for the rest instead of making the patient answer it."""
        if via == "voice" and FRAGMENT.match(text or ""):
            self.pending_words = (getattr(self, "pending_words", "") + " " + text).strip()
            self.ctx.log("(waiting for the rest of the sentence: %r)" % self.pending_words)
            return
        if getattr(self, "pending_words", ""):
            text = self.pending_words + " " + text
            self.pending_words = ""
        ht = ("(typed in the chat) " + text) if via == "typed" else text   # what the model reads
        with self.lock:
            g = self.gen
            merged = False
            if g and not g["cancel"]:
                g["cancel"] = True
                if g.get("stream") and hasattr(self.llm, "cancel"):
                    self.llm.cancel(g["stream"])
                if not g["spoken"]:                                     # nothing said yet: one turn of the trainee
                    if self.history and self.history[-1]["role"] == "user":
                        self.history[-1]["content"] += " " + ht
                        self.history[-1]["image"] = image or self.history[-1].get("image")
                        merged = True
            if not merged:
                if self.history and self.history[-1]["role"] == "user":    # two turns in a row (a reply was dropped)
                    self.history[-1]["content"] += " " + ht
                    self.history[-1]["image"] = image or self.history[-1].get("image")
                else:
                    self.history.append({"role": "user", "content": ht, "image": image})
            rec = {"who": "trainee", "text": text, "via": via, "t": round(time.time() - self.t0, 2)}
            if stt_s is not None:
                rec["stt_s"] = round(stt_s, 2)
            if image is not None:
                rec["picture"] = True
            self.turns.append(rec)
            self.reply_seq += 1
            gen = {"id": "r%d" % self.reply_seq, "cancel": False, "spoken": [], "t_end": t_end or time.time()}
            self.gen = gen
        self.send(type="heard", text=text, via=via)
        self.say_line(rec)
        self.work.put(gen)

    def interrupted(self, rid, heard):
        rec = None
        with self.lock:
            for h in reversed(self.history):
                if h["role"] == "assistant" and h.get("rid") == rid:
                    h["content"] = (heard.strip() + " —") if heard.strip() else "—"
                    h["cut"] = True
                    break
            for r in reversed(self.turns):
                if r.get("who") == "patient" and r.get("rid") == rid:
                    r["interrupted"] = True
                    r["heard"] = heard
                    rec = r
                    break
            if self.gen and self.gen["id"] == rid:
                self.gen["cancel"] = True
                if self.gen.get("stream") and hasattr(self.llm, "cancel"):
                    self.llm.cancel(self.gen["stream"])
            self.play_until = 0
        self.ctx.log("Interrupted %s after: %r" % (rid, heard[:80]))
        if rec is not None and rec.get("text"):
            self.say_line(rec, update=True)

    def say(self, gen, s, affect, rec, llm_s):
        """One sentence: speech, sent to the view in pieces; False when the reply was cancelled."""
        if gen["cancel"] or not s:
            return not gen["cancel"]
        t1 = time.time()
        audio = self.speak_audio(s)
        if gen["cancel"]:
            return False
        if self.talker is not None:
            return self.say_face(gen, s, affect, rec, llm_s, audio, t1)
        pieces = self.encode(audio)
        words = s.split()
        total = sum(x[1] for x in pieces) or 1.0
        used = 0
        for j, (b, secs, mime) in enumerate(pieces):
            n = len(words) if j == len(pieces) - 1 else int(round(len(words) * secs / total))
            piece_text = " ".join(words[used:used + n]); used += n
            gen["seq"] = gen.get("seq", 0) + 1
            self.send(type="audio", reply=gen["id"], seq=gen["seq"], audio=base64.b64encode(b).decode("ascii"), mime=mime,
                      text=piece_text, affect=affect, last=False)
            self.play_until = max(self.play_until, time.time() + 0.6) + secs
        gen["spoken"].append(s)
        if rec.get("first_sound_s") is None:
            rec["first_sound_s"] = round(time.time() - gen["t_end"], 2)
            rec["tts_first_s"] = round(time.time() - t1, 2)
            self.send(type="latency", seconds=rec["first_sound_s"])
            self.ctx.log("Turn %s: end of your turn -> first sound %.2f s (model %.2f s to the first sentence, its speech %.2f s)" % (
                gen["id"], rec["first_sound_s"], llm_s, time.time() - t1))
        return True

    def say_face(self, gen, s, affect, rec, llm_s, audio, t1):  # noqa: C901
        """One sentence with the photo face: the frames are made a batch at a time (MuseTalk), and each second of
        sound goes out with its second of face video as soon as both are ready."""
        import numpy as np
        fps = self.face_fps
        a16 = self.T.resample(audio, 24000, 16000)
        total = len(audio) / 24000.0
        n_pieces = max(1, int(np.ceil(total / PIECE_S)))
        per = int(round(PIECE_S * fps))
        words = s.split()
        st = {"used": 0, "j": 0, "first_at": None, "tts": time.time() - t1, "batch": None, "webm": 0.0}
        t_face = time.time()

        def send_piece(fr, last):
            j = st["j"]
            a = audio[int(j * PIECE_S * 24000):] if last else audio[int(j * PIECE_S * 24000):int((j + 1) * PIECE_S * 24000)]
            st["j"] += 1
            if len(a) == 0:
                return
            enc = self.encode(a)
            b, secs, mime = enc[0] if len(enc) == 1 else (b"".join(x[0] for x in enc), sum(x[1] for x in enc), enc[0][2])
            video = ""
            if fr:
                tw = time.time()
                big = getattr(self, "driven", False)
                # one telemetry item is at most 60 KB after base64 (x4/3): the video gets what the sound and text leave
                room = max(6000, 42000 - len(b) - 3 * len(s))
                vb = self.T.Talker.webm(fr, fps, 300 if big else 140, max_bytes=min(45000 if big else 29000, room))
                if len(vb) > room + 2000:
                    self.ctx.log("Face: a piece's video came out %d KB, sent without it" % (len(vb) // 1024))
                    vb = b""
                video = base64.b64encode(vb).decode("ascii") if vb else ""
                if st["first_at"] is None:
                    st["webm"] = time.time() - tw
            n = len(words) - st["used"] if last else int(round(len(words) * secs / max(0.01, total)))
            piece_text = " ".join(words[st["used"]:st["used"] + n]); st["used"] += n
            gen["seq"] = gen.get("seq", 0) + 1
            self.send(type="audio", reply=gen["id"], seq=gen["seq"], audio=base64.b64encode(b).decode("ascii"), mime=mime,
                      text=piece_text, affect=affect, last=False, video=video, vframes=len(fr), vfps=fps)
            self.play_until = max(self.play_until, time.time() + 0.6) + secs
            if st["first_at"] is None:
                st["first_at"] = time.time()

        buf = []
        late = None
        try:
            if getattr(self, "voice_only", False):
                raise _VoiceOnly()
            kw = {}
            if getattr(self, "driven", False):
                af = affect if isinstance(affect, dict) else {}
                kw = {"emotion": af.get("emotion") or "neutral", "intensity": af.get("intensity", 0.6), "batch": 5}
            else:
                kw = {"batch": 16}
            total = int(len(a16) / 16000.0 * fps)
            cap = float(getattr(self, "face_cap", 0) or 0)
            # slower than real time: start once enough is made that the rest arrives before it is needed (no stops)
            need = int(total * max(0.0, 1.0 - cap / float(fps))) if 0 < cap < fps else 0
            made = 0
            import queue as _q
            q, stopf = _q.Queue(), {"v": False}

            def produce():                           # the face, made alongside: the voice never waits on it for long
                try:
                    for p in self.talker.speak_iter(self.face, a16, fps=fps, cancel=lambda: gen["cancel"] or stopf["v"], **kw):
                        q.put(p)
                        if p is None:
                            return
                except Exception as e:  # noqa: BLE001
                    q.put(e)
                q.put(StopIteration)
            threading.Thread(target=produce, daemon=True, name="face-sentence").start()
            # how long this GPU needs before the voice can start with lips: its first frame, then enough frames made
            # that the rest arrives in time (it makes cap frames a second; the sentence needs fps)
            first = float(getattr(self, "face_first", 2.5) or 2.5)
            ahead = (total / float(fps)) * max(0.0, 1.0 - cap / float(fps)) if 0 < cap < fps else 0.0
            wait = min(FACE_WAIT_MAX_S, max(FACE_WAIT_S, 1.0 + first * 1.3 + ahead * 1.2))
            deadline = time.time() + wait
            while True:
                if gen["cancel"]:
                    stopf["v"] = True
                    return False
                try:
                    part = q.get(timeout=max(0.05, deadline - time.time()) if not st.get("go") else 6.0)
                except _q.Empty:
                    late = ("not ready to keep up after %.1f s (%d of %d frames)" % (time.time() - t_face, made, total)
                            if not st.get("go") else "stalled for 6 s")
                    stopf["v"] = True
                    break
                if part is StopIteration:
                    break
                if isinstance(part, Exception):
                    raise part
                if part is None or gen["cancel"]:
                    stopf["v"] = True
                    return False
                buf.extend(part)
                made += len(part)
                if st["batch"] is None:
                    st["batch"] = time.time() - t_face
                # the speed the face has right now (the model writing at the same time slows it): start the voice only
                # when the frames still to make will arrive before they are needed, so it never stops mid-sentence
                if not st.get("go"):
                    el = max(0.05, time.time() - t_face - (st["batch"] or 0))
                    rate = max(0.5, (made - len(part)) / el) if made > len(part) else max(0.5, cap or 5.0)
                    # the last frame is needed total/fps seconds after the voice starts: the rest must be drawn by then
                    st["go"] = made >= total or (total - made) / (0.9 * rate) <= total / float(fps) - 0.25
                while len(buf) >= per and st["j"] < n_pieces - 1 and st.get("go"):
                    send_piece(buf[:per], False)
                    buf = buf[per:]
        except _VoiceOnly:
            pass
        except Exception as e:  # noqa: BLE001
            self.ctx.log("Face: %s (the rest of this sentence without lips)" % e)
        if late:
            buf = []
            self.face_late = getattr(self, "face_late", 0) + 1
            self.ctx.log("Face: too slow for this sentence (%s): the voice goes on without lips" % late)
            if self.face_late >= 3 and not getattr(self, "voice_only", False):
                self.voice_only = True
                self.ctx.log("Face: too slow on this GPU three times running: the rest of the session speaks with the listening face only")
                self.send(type="error", text="The face cannot keep up on this GPU (it is short of memory or busy): the patient goes on speaking without moving the lips, so the replies are not delayed.")
        elif st.get("go"):
            self.face_late = 0
        if gen["cancel"]:
            return False
        while st["j"] < n_pieces - 1:               # what is left (without lips if the face failed or was late)
            send_piece(buf[:per], False)
            buf = buf[per:]
        send_piece(buf, True)
        gen["spoken"].append(s)
        if rec.get("first_sound_s") is None and st["first_at"] is not None:
            rec["first_sound_s"] = round(st["first_at"] - gen["t_end"], 2)
            rec["tts_first_s"] = round(st["first_at"] - t1, 2)
            self.send(type="latency", seconds=rec["first_sound_s"])
            self.ctx.log("Turn %s: end of your turn -> first sound %.2f s (model %.2f s to the first sentence, then voice and the first second of face %.2f s: voice %.2f s, first lips %.2f s, video %.2f s; face at %d fps, %s)" % (
                gen["id"], rec["first_sound_s"], llm_s, st["first_at"] - t1, st["tts"], st["batch"] or 0, st["webm"], fps, self.talker.stats))
        return True

    def _messages(self):
        with self.lock:
            msgs = []
            for h in self.history:
                content = h["content"]
                if h["role"] == "assistant" and h.get("cut"):
                    content += "  (you were interrupted here)"
                msgs.append({"role": h["role"], "content": content})
            last = self.history[-1] if self.history else None
            if last is not None and last["role"] == "user" and last.get("image"):
                msgs[-1] = {"role": "user", "content": [
                    {"type": "text", "text": last["content"] + "\n\n[What you see on the video call right now: the picture below, from the therapist's camera.]"},
                    {"type": "image", "media_type": "image/jpeg", "data": last["image"]}]}
            if msgs and msgs[0]["role"] != "user":
                msgs.insert(0, {"role": "user", "content": "(The session begins.)"})
        return msgs

    def _begin(self, gen, affect, llm_s):
        """The patient's turn enters the conversation (so an interruption can cut it) and the record."""
        if isinstance(affect, dict):
            if not affect.pop("tagged", True):           # the model gave no mood: the patient's own, not a blank face
                affect.update(self.affect0)
                self.ctx.log("Affect %s: none given by the model, the patient's own (%s %.1f)" % (gen["id"], affect["emotion"], affect["intensity"]))
            else:
                self.ctx.log("Affect %s: %s %.1f" % (gen["id"], affect.get("emotion"), float(affect.get("intensity") or 0)))
        with self.lock:
            self.history.append({"role": "assistant", "content": "", "rid": gen["id"]})
            rec = {"who": "patient", "text": "", "rid": gen["id"], "affect": affect, "t": round(time.time() - self.t0, 2), "llm_first_s": round(llm_s, 2)}
            self.turns.append(rec)
        return rec

    def _finish(self, gen, rec, text, reply):
        with self.lock:
            for h in reversed(self.history):
                if h.get("rid") == gen["id"]:
                    if not h.get("cut"):
                        h["content"] = text if not gen["cancel"] else (" ".join(gen["spoken"]) + " —").strip()
                        h["cut"] = h.get("cut") or bool(gen["cancel"] and gen["spoken"])
                    if not h["content"].strip(" —"):
                        self.history.remove(h)
                    break
            rec["text"] = text
            if reply is not None:
                rec["tokens"] = [reply.input_tokens, reply.output_tokens]
            if gen["cancel"] and not rec.get("interrupted"):
                rec["interrupted"] = bool(gen["spoken"])
                rec["heard"] = " ".join(gen["spoken"])
            keep = bool(gen["spoken"])
            if not keep and rec in self.turns:
                self.turns.remove(rec)
        if keep:
            self.say_line(rec)

    def generate(self, gen):
        """The patient's reply, spoken sentence by sentence as it is written (streamed with the local model); stops at
        once when the trainee cuts in."""
        ctx = self.ctx
        self.state("thinking")
        msgs = self._messages()
        kw = dict(system=self.system, max_tokens=int(ctx.params.get("max_tokens") or 220), temperature=float(ctx.params.get("temperature") or 0.8))
        think = self.local and ctx.params.get("thinking", False) not in (False, "false", "0", 0, None)
        if think:                                      # the model thinks first: its thoughts need tokens of their own
            kw["think"] = True
            kw["max_tokens"] += 700
        t = time.time()
        affect, rec, buf, text_all, reply = None, None, "", [], None
        typed = None                                   # [typed]: this reply goes to the chat, not to the voice
        try:
            if hasattr(self.llm, "stream"):
                st = self.llm.stream(msgs, **kw)
                gen["stream"] = st.id
                pieces = iter(st)
                if (self.local and not getattr(self, "remote_hello", None) and getattr(self, "mind_gpu", None) is None
                        and getattr(self, "talker", None) is not None and not getattr(self, "voice_only", False)):
                    acc = []                           # one card: the whole reply first, then the voice and the face
                    for p in pieces:
                        if gen["cancel"]:
                            self.llm.cancel(st.id)
                            break
                        if "t_first" not in gen:
                            gen["t_first"] = time.time() - t
                        gen["n_pieces"] = gen.get("n_pieces", 0) + 1
                        acc.append(p)
                    el = time.time() - t
                    ctx.log("Model: first word after %.2f s, the whole reply after %.2f s (%d pieces, %.1f a second)" % (
                        gen.get("t_first", 0), el, len(acc), len(acc) / max(0.05, el - gen.get("t_first", 0))))
                    gen["n_pieces"] = 0
                    gen["whole"] = True                # spoken as one piece: no gaps between its sentences
                    pieces = iter(["".join(acc)] if acc and not gen["cancel"] else [])
            else:
                r = self.llm.chat(msgs, **kw)
                st, pieces = None, iter([r.text])
                reply = r
            for piece in pieces:
                if gen["cancel"]:
                    if st is not None:
                        self.llm.cancel(st.id)
                    break
                if "t_first" not in gen:
                    gen["t_first"] = time.time() - t
                gen["n_pieces"] = gen.get("n_pieces", 0) + 1
                buf += piece
                if affect is None:                     # the affect tag first ([sad 0.6]), after any thinking
                    b = re.sub(r"(?s)^\s*<think>.*?</think>", "", buf)
                    if think and "</think>" in b:            # a template that opened the thinking itself: only its end shows
                        b = b.split("</think>", 1)[1]
                    elif think and "[" not in b[:3] and len(b) < 4000:
                        continue                               # still thinking (never said)
                    if b.lstrip().startswith("<think>"):
                        continue
                    if "]" not in b and len(b) < 40:
                        continue
                    affect, buf = parse_reply(b)[0], re.sub(r"^\s*\[[^\]]{0,40}\]\s*", "", b)
                    rec = self._begin(gen, affect, time.time() - t)
                if typed is None:
                    bl = buf.lstrip()
                    if not bl or (bl.startswith("[") and "]" not in bl and len(bl) < 14):
                        continue
                    mt = TYPED.match(buf)
                    typed = bool(mt)
                    if mt:
                        buf = buf[mt.end():]
                        self.state("typing")
                if typed:
                    continue
                while True:                            # whole sentences go to the voice as they are complete
                    if gen.get("whole"):
                        break
                    m = None
                    for mm in re.finditer(r"[.!?…]+[\"')\]]*(\s+)", buf):
                        if mm.end() >= 18:
                            m = mm
                            break
                    if m is None:
                        break
                    sentence, buf = clean(buf[:m.end()]), buf[m.end():]
                    if sentence:
                        if not text_all:
                            el = time.time() - t
                            ctx.log("Model: first word after %.2f s, first sentence after %.2f s (%d pieces, %.1f a second)" % (
                                gen.get("t_first", 0), el, gen.get("n_pieces", 0), gen.get("n_pieces", 0) / max(0.05, el - gen.get("t_first", 0))))
                        text_all.append(sentence)
                        if not self.say(gen, sentence, affect, rec, rec["llm_first_s"]):
                            break
            if st is not None and st.reply is not None:
                reply = st.reply
        except Exception as e:
            ctx.log("Model error: %s" % e)
            self.send(type="error", text="The model did not answer: %s" % str(e)[:200])
            self.state("listening")
            if rec is not None:
                self._finish(gen, rec, " ".join(text_all), reply)
            return
        if affect is None:                             # a reply too short for the tag test, or no tag at all
            affect, buf = parse_reply(buf)
            rec = self._begin(gen, affect, time.time() - t)
        if typed is None and TYPED.match(buf):
            typed, buf = True, buf[TYPED.match(buf).end():]
        if typed and not gen["cancel"]:               # typed in the chat: the whole message at once, nothing spoken
            msg = re.sub(r"\s+", " ", re.sub(r"\[[^\]]{0,40}\]", "", buf)).strip()
            if msg:
                text_all = [msg]
                gen["spoken"].append(msg)
                rec["via"] = "typed"
                if rec.get("first_sound_s") is None:
                    rec["first_sound_s"] = round(time.time() - gen["t_end"], 2)
            self.state("listening")
        elif not gen["cancel"]:
            last = clean(buf)
            if last:
                text_all.append(last)
                self.say(gen, last, affect, rec, rec["llm_first_s"])
        if gen["cancel"] and not gen["spoken"]:
            ctx.log("Reply %s dropped (the trainee went on talking)." % gen["id"])
        elif not gen["spoken"]:                       # nothing to say came out ("...", a lone tag): never leave the call waiting
            raw = re.sub(r"\s+", " ", buf or "")[:80]
            if not gen.get("retried"):
                ctx.log("Reply %s came out empty (%r): asked again" % (gen["id"], raw))
                self._finish(gen, rec, "", reply)
                gen["retried"] = True
                for k in ("t_first", "whole", "stream"):
                    gen.pop(k, None)
                gen["n_pieces"] = 0
                return self.generate(gen)
            ctx.log("Reply %s empty again (%r): the patient stays silent" % (gen["id"], raw))
            self.send(type="silent", reply=gen["id"])
            self.state("listening")
        self._finish(gen, rec, " ".join(text_all), reply)
        self.send(type="affect", affect=affect)
        self.save()

    def worker(self):
        while not self.stop:
            try:
                gen = self.work.get(timeout=0.2)
            except queue.Empty:
                continue
            # only the newest request matters: older ones were cancelled by it
            while True:
                try:
                    gen = self.work.get_nowait()
                except queue.Empty:
                    break
            if gen["cancel"]:
                continue
            try:
                self.generate(gen)
            except Exception as e:
                import traceback
                self.ctx.log("Reply failed: %s\n%s" % (e, traceback.format_exc()[-1500:]))
                self.state("listening")

    # ---------------------------------------------------------------- pictures
    def picture(self, timeout=3.0):
        """One frame from the view's camera: asked on camera_request, answered on the camera channel."""
        self.req_seq += 1
        rid = "p%d" % self.req_seq
        self.ctx.telemetry("camera_request", {"picture": True, "id": rid})
        chan = str(self.ctx.params.get("camera_channel") or "camera")
        end, other = time.time() + timeout, None
        while time.time() < end:
            for m in self.ctx.messages(chan) or []:
                d = m.get("data", m) if isinstance(m, dict) else m
                if isinstance(d, dict) and d.get("image"):
                    url = d["image"]
                    data = url.split(",", 1)[1] if url.startswith("data:") else url
                    if str(d.get("request")) == rid:
                        return data
                    other = data                                    # a frame sent by hand also does
            if other:
                return other
            time.sleep(0.05)
        self.ctx.log("No picture came from the camera (is it on?).")
        return None

    # ---------------------------------------------------------------- record
    def save(self):
        try:
            with open(self.transcript_path, "w", encoding="utf-8") as f:
                f.write(self.transcript())
            with open(self.turns_path, "w", encoding="utf-8") as f:
                for r in self.turns:
                    f.write(json.dumps(r, ensure_ascii=False) + "\n")
        except Exception as e:
            self.ctx.log("Could not write the transcript: %s" % e)

    def transcript(self):
        lines = ["# Session with %s" % self.name, "",
                 "%s · %s · voice %s · %s · %s" % (time.strftime("%Y-%m-%d %H:%M", time.localtime(self.t0)), self.lang["name"], self.voice,
                                                  self.difficulty, getattr(self.llm, "model", "LLM block")), ""]
        for r in self.turns:
            mm = "%02d:%02d" % (int(r["t"]) // 60, int(r["t"]) % 60)
            if r["who"] == "trainee":
                lines.append("**%s · Therapist:** %s%s" % (mm, r["text"], " *(showed a picture)*" if r.get("picture") else ""))
            else:
                a = r.get("affect") or {}
                said = r["text"]
                if r.get("interrupted"):
                    rest = said[len(r.get("heard") or ""):].strip() if said.startswith(r.get("heard") or "") else said
                    said = "%s — *(interrupted%s)*" % (r.get("heard") or "", "; not heard: " + rest if rest else "")
                lines.append("**%s · %s** *[%s %.1f]*: %s" % (mm, self.name, a.get("emotion", "?"), float(a.get("intensity", 0)), said))
            lines.append("")
        return "\n".join(lines)


def np_zeros(n):
    import numpy as np
    return np.zeros(n, np.float32)


def release_ram(ctx=None):
    """Gives back to the system the RAM loading used and no longer needs (gc, the CUDA cache, then the working set
    trimmed on Windows, malloc_trim on Linux): pages still in use come back from disk on their own."""
    import gc
    import ctypes
    before = _rss()
    gc.collect()
    try:
        import torch
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except Exception:
        pass
    try:
        if os.name == "nt":
            ctypes.windll.psapi.EmptyWorkingSet(ctypes.windll.kernel32.GetCurrentProcess())
        else:
            ctypes.CDLL("libc.so.6").malloc_trim(0)
    except Exception:
        pass
    after = _rss()
    if ctx is not None and before is not None and after is not None:
        ctx.log("RAM after loading: %.2f GB (%.2f GB given back)" % (after, max(0.0, before - after)))


def _flags():
    return 0x08000000 if os.name == "nt" else 0


def _gpu_total():
    """{name, util, used_gb, total_gb} of GPU 0 (nvidia-smi; else torch), or {}."""
    import subprocess
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=name,utilization.gpu,memory.used,memory.total", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=5, creationflags=_flags()).stdout.strip().splitlines()
        if out:
            name, util, used, total = [x.strip() for x in out[0].split(",")][:4]
            return {"name": name, "util": float(util), "used_gb": round(float(used) * 1.048576 / 1000, 2), "total_gb": round(float(total) * 1.048576 / 1000, 2)}
    except Exception:
        pass
    try:
        import torch
        if torch.cuda.is_available():
            free, total = torch.cuda.mem_get_info(0)
            return {"name": torch.cuda.get_device_name(0), "used_gb": round((total - free) / 1e9, 2), "total_gb": round(total / 1e9, 2)}
    except Exception:
        pass
    return {}


def _gpu_by_pid():
    """GB of the GPU each process holds ({pid: GB}); empty where the driver does not tell (Windows WDDM often does not)."""
    import subprocess
    out = {}
    try:
        rows = subprocess.run(["nvidia-smi", "--query-compute-apps=pid,used_memory", "--format=csv,noheader,nounits"],
                              capture_output=True, text=True, timeout=5, creationflags=_flags()).stdout.strip().splitlines()
        for r in rows:
            p = [x.strip() for x in r.split(",")]
            if len(p) >= 2 and p[0].isdigit() and p[1].replace(".", "").isdigit():
                out[int(p[0])] = round(float(p[1]) * 1.048576 / 1000, 2)
    except Exception:
        pass
    return out


def _rss(pid=None, children=False):
    """GB of RAM a process holds (psutil), or None."""
    try:
        import psutil
        p = psutil.Process(pid or os.getpid())
        n = p.memory_info().rss
        if children:
            n += sum(c.memory_info().rss for c in p.children(recursive=True))
        return round(n / 1e9, 3)
    except Exception:
        return None


def _ram_total():
    try:
        import psutil
        vm = psutil.virtual_memory()
        return {"used_gb": round((vm.total - vm.available) / 1e9, 2), "total_gb": round(vm.total / 1e9, 2)}
    except Exception:
        pass
    try:
        if os.name == "nt":
            import ctypes

            class MS(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong), ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong), ("ullTotalVirtual", ctypes.c_ulonglong),
                            ("ullAvailVirtual", ctypes.c_ulonglong), ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            m = MS(); m.dwLength = ctypes.sizeof(MS)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
            return {"used_gb": round((m.ullTotalPhys - m.ullAvailPhys) / 1e9, 2), "total_gb": round(m.ullTotalPhys / 1e9, 2)}
        info = {}
        with open("/proc/meminfo") as f:
            for line in f:
                k, v = line.split(":", 1)
                info[k] = int(v.split()[0]) * 1024
        return {"used_gb": round((info["MemTotal"] - info.get("MemAvailable", 0)) / 1e9, 2), "total_gb": round(info["MemTotal"] / 1e9, 2)}
    except Exception:
        return {}


def _mind_pid(S):
    return getattr(getattr(getattr(S, "llm", None), "proc", None), "pid", None)


def mem_snapshot(S):
    """What this process and the GPU hold now, to measure what one piece takes as it loads."""
    s = {"rss": _rss(), "torch": None, "dev": None, "mind": None, "me": None}
    try:
        import torch
        if torch.cuda.is_available():
            s["torch"] = torch.cuda.memory_reserved() / 1e9
            free, total = torch.cuda.mem_get_info(0)
            s["dev"] = (total - free) / 1e9
            by = _gpu_by_pid()
            s["me"] = by.get(os.getpid())
            pid = _mind_pid(S)
            s["mind"] = by.get(pid) if pid else 0.0
    except Exception:
        pass
    return s


PIECES = {"stt": "Whisper (speech to text)", "voice": "Kokoro (voice)", "face": "Face"}


def mem_mark(S, sid, state):
    """Called by the checklist: when a piece starts loading its snapshot, when it is done what it took (GPU and RAM)."""
    if sid not in PIECES:
        return
    marks = S.__dict__.setdefault("mem_marks", {})
    parts = S.__dict__.setdefault("mem_parts", {})
    try:
        if state == "doing" and sid not in marks:
            marks[sid] = mem_snapshot(S)
        elif state in ("done", "error") and sid in marks and sid not in parts:
            a, b = marks[sid], mem_snapshot(S)
            gpu = None
            if a["me"] is not None and b["me"] is not None:           # the driver tells what this process holds: exact
                gpu = b["me"] - a["me"]
            elif a["dev"] is not None and b["dev"] is not None:
                dev = b["dev"] - a["dev"]
                if a["mind"] is not None and b["mind"] is not None:
                    dev -= (b["mind"] - a["mind"])
                gpu = dev
            if gpu is not None and a["torch"] is not None and b["torch"] is not None:
                gpu = max(gpu if a["mind"] is not None or a["me"] is not None else 0.0, b["torch"] - a["torch"])
            ram = (b["rss"] - a["rss"]) if a["rss"] is not None and b["rss"] is not None else None
            name = PIECES[sid]
            if sid == "face":
                name = "Face (FlashHead Lite)" if getattr(S, "flash", False) else "Face (Ditto, driven photo)" if getattr(S, "driven", False) else ("Face (MuseTalk)" if getattr(S, "photo", None) is not None else "Face")
            parts[sid] = {"name": name, "gpu_gb": round(max(0.0, gpu), 2) if gpu is not None else None, "ram_gb": round(max(0.0, ram), 2) if ram is not None else None}
    except Exception:
        pass


def memory_now(S):
    """The worker's GPU and RAM now, in total and itemized for each piece of the pipeline:
    {gpu: {name, util, used_gb, total_gb, mind_gb}, ram: {used_gb, total_gb, session_gb},
     items: {gpu: [{name, gb, note}], ram: [{name, gb, note}]}}."""
    d = {}
    g = _gpu_total()
    if g:
        d["gpu"] = g
    r = _ram_total()
    if r:
        d["ram"] = r
    by = _gpu_by_pid() if g else {}
    mpid = _mind_pid(S)
    parts = dict(getattr(S, "mem_parts", {}) or {})
    gi, ri = [], []
    # the patient's mind: a process of its own
    mname = "Patient's mind (%s)" % getattr(getattr(S, "llm", None), "model", "LLM block") if getattr(S, "local", False) else None
    mind_gpu = by.get(mpid) if mpid else None
    if mname and mind_gpu is None and getattr(S, "llm", None) is not None:
        mind_gpu = (getattr(S.llm, "_info", {}) or {}).get("gpu_gb")             # what its weights took, when the driver does not tell
        mnote = "its weights (the driver does not give it per process)" if mind_gpu else ""
    else:
        mnote = ""
    if mname and g:
        bits = (getattr(S.llm, "_info", {}) or {}).get("bits") if getattr(S, "llm", None) is not None else None
        gi.append({"name": mname, "gb": mind_gpu, "note": ("%d-bit" % bits if bits else "") + ((" · " if bits and mnote else "") + mnote)})
        if "gpu" in d and mind_gpu:
            d["gpu"]["mind_gb"] = mind_gpu
    mind_ram = _rss(mpid) if mpid else None
    if mname:
        ri.append({"name": mname, "gb": mind_ram, "note": "its own process"})
    # the session's own process: Whisper, Kokoro, the face (each what it took as it loaded), and the rest
    me_gpu = by.get(os.getpid())
    me_ram = _rss()
    known_g = known_r = 0.0
    for sid in ("stt", "voice", "face"):
        p = parts.get(sid)
        if not p:
            continue
        if g and p.get("gpu_gb") is not None:
            gi.append({"name": p["name"], "gb": p["gpu_gb"], "note": "measured as it loaded"}); known_g += p["gpu_gb"]
        if p.get("ram_gb") is not None:
            ri.append({"name": p["name"], "gb": p["ram_gb"], "note": "measured as it loaded"}); known_r += p["ram_gb"]
    if g:
        if me_gpu is not None:
            gi.append({"name": "Session (CUDA, buffers, the rest)", "gb": round(max(0.0, me_gpu - known_g), 2), "note": ""})
            mine = me_gpu + (mind_gpu or 0)
        else:
            try:
                import torch
                rest = max(0.0, torch.cuda.memory_reserved() / 1e9 - known_g) + 0.4         # + the CUDA context, about 0.4 GB
                gi.append({"name": "Session (CUDA, buffers, the rest)", "gb": round(rest, 2), "note": "estimated"})
                mine = known_g + rest + (mind_gpu or 0)
            except Exception:
                mine = known_g + (mind_gpu or 0)
        gi.append({"name": "Other programs (browser, desktop, ...)", "gb": round(max(0.0, g["used_gb"] - mine), 2), "note": "the rest of what is used"})
    if me_ram is not None:
        ri.append({"name": "Session (Python, libraries, buffers)", "gb": round(max(0.0, me_ram - known_r), 2), "note": ""})
        if "ram" in d:
            d["ram"]["session_gb"] = round(me_ram + (mind_ram or 0), 2)
            ri.append({"name": "Other programs", "gb": round(max(0.0, d["ram"]["used_gb"] - me_ram - (mind_ram or 0)), 2), "note": ""})
    d["items"] = {"gpu": gi, "ram": ri}
    # the patient's mind elsewhere: its own section (another worker, or another GPU of this one)
    import socket
    extra = []
    rm = getattr(getattr(S, "llm", None), "mem", None) if getattr(S, "remote_hello", None) else None
    if rm:
        extra.append(dict(rm, title="%s · patient's mind (second worker)" % (rm.get("worker") or rm.get("host", "?"))))
    elif getattr(S, "mind_gpu", None) is not None:
        try:
            import torch
            free, total = torch.cuda.mem_get_info(S.mind_gpu)
            used = (total - free) / 1e9
            extra.append({"title": "GPU %d of this worker · patient's mind" % S.mind_gpu,
                          "gpu": {"name": torch.cuda.get_device_name(S.mind_gpu), "used_gb": round(used, 2), "total_gb": round(total / 1e9, 2)},
                          "items": {"gpu": [{"name": mname or "Patient's mind", "gb": mind_gpu, "note": ""}], "ram": []}})
        except Exception:
            pass
    d["host"] = socket.gethostname()
    d["title"] = "%s · %s" % (os.environ.get("ESASIM_WORKER_NAME") or d["host"], "face and voice" if extra or getattr(S, "remote_hello", None) else "face, voice and the patient's mind")
    if extra:
        d["machines"] = extra
    return d


def start_memory_monitor(ctx, S, every=2.0):
    """Every few seconds, the worker's GPU and RAM to the call view (its memory strip), until the session ends."""
    def loop():
        while not getattr(S, "stop", False):
            try:
                d = memory_now(S)
                if d:
                    d.update(type="memory", kind="memory", t=round(time.time(), 3))
                    ctx.telemetry("patient", d)
            except Exception:
                pass
            time.sleep(every)
    threading.Thread(target=loop, daemon=True, name="memory-monitor").start()


def run(ctx):
    import numpy as np
    os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
    os.environ.setdefault("HF_HUB_DISABLE_XET", "1")          # Xet downloads hung on a Linux GPU server: plain HTTPS
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")
    hf = data_dir("huggingface")
    os.environ.setdefault("HF_HOME", hf)
    import warnings
    warnings.filterwarnings("ignore")
    plain_log = ctx.log

    def log(*a):                                 # the run's log, and the view's Log dialog
        msg = " ".join(str(x) for x in a)
        plain_log(msg)
        try:
            ctx.telemetry("log", {"text": msg[:600]})
        except Exception:
            pass
    ctx.log = log
    p = ctx.params
    S = Session(ctx)
    S.stop = False
    # The conversation is private: it is never a result of the run (results can be moved to the project's GitHub by
    # Settings > Results and cache). The transcript and the turns go to a folder of this worker outside the runs.
    base = os.environ.get("ESASIM_DATA_DIR") or os.path.expanduser("~")
    priv = os.path.join(base, "private", "virtual-patient", "run-%s" % (os.environ.get("ESASIM_JOB_ID") or time.strftime("%Y%m%d-%H%M%S")))
    os.makedirs(priv, exist_ok=True)
    S.private_dir = priv
    S.transcript_path = os.path.join(priv, "session.md")
    S.turns_path = os.path.join(priv, "turns.jsonl")
    ctx.log("Transcript: kept only on this worker, in %s (never in the run's results, so never on GitHub)" % priv)
    start_memory_monitor(ctx, S)
    ctx.telemetry("patient", {"type": "hello", "kind": "hello", "name": S.name, "language": S.lang["code"], "patient": S.patient_key,
                              "difficulty": S.difficulty, "t": time.time()})
    S.state("loading", S.affect0)
    S.check("worker", "doing", "starting")
    ctx.progress(2, "Loading the models")
    if not S.local:
        _ = ctx.llm                              # fails early without an LLM block
    end_reason = "error"
    try:
        try:
            S.load()
        except Exception as e:
            for s in S.steps:
                if s["state"] == "doing":
                    S.check(s["id"], "error", str(e).splitlines()[0][:200] if str(e) else type(e).__name__)
            raise
        S.t0 = time.time()                       # the session's clock starts now, not while the models loaded
        th = threading.Thread(target=S.worker, daemon=True)
        th.start()
        S.state("listening", S.affect0)
        ctx.log("%s is ready (%s, voice %s)." % (S.name, S.lang["name"], S.voice))
        minutes = float(p.get("minutes") or 50)
        vch = str(p.get("voice_channel") or "voice")
        utts = {}                                # utt -> {"pcm": {seq: samples}, "t": first time}
        pieces_in = 0
        last_beat = 0
        if p.get("opening"):
            S.history.append({"role": "user", "content": "(The session begins: the therapist has just greeted you and is waiting for you to start.)"})
            S.reply_seq += 1
            g = {"id": "r%d" % S.reply_seq, "cancel": False, "spoken": [], "t_end": time.time()}
            S.gen = g
            S.work.put(g)
        end_reason = "time"
        S.stt_q = queue.Queue()

        def stt_worker():
            while not S.stop:
                try:
                    pcm, dur, t_end = S.stt_q.get(timeout=0.5)
                except queue.Empty:
                    continue
                try:
                    t = time.time()
                    text = S.transcribe(pcm)
                    stt_s = time.time() - t
                    if not text or HALLUCINATIONS.match(text):
                        ctx.log("(ignored: %r, %.1f s)" % (text, dur))
                        continue
                    if time.time() < S.play_until and BACKCHANNEL.match(text):
                        ctx.log("(backchannel while the patient talks: %r)" % text)
                        continue
                    image = None
                    mode = S.look_mode.lower()
                    if mode.startswith("every") or (mode.startswith("when") and LOOK[S.lang["code"]].search(text)):
                        image = S.picture()
                    ctx.log("Trainee (%.1f s audio, STT %.2f s): %s" % (dur, stt_s, text))
                    S.user_turn(text, "voice", image=image, t_end=t_end, stt_s=stt_s)
                except Exception as e:  # noqa: BLE001
                    ctx.log("Speech to text failed: %s" % e)
        threading.Thread(target=stt_worker, daemon=True).start()
        if S.whisper is None and S.device == "cuda":
            import torch
            if torch.cuda.get_device_properties(0).total_memory > 12e9:      # room: ready in case the browser cannot listen
                threading.Thread(target=S.load_stt, daemon=True).start()
        while time.time() - S.t0 < minutes * 60:
            got = False
            for m in ctx.messages(vch) or []:
                d = m.get("data", m) if isinstance(m, dict) else m
                if not isinstance(d, dict) or "pcm" not in d:
                    continue
                got = True
                pieces_in += 1
                if pieces_in == 1:
                    ctx.log("Your voice is arriving (first piece: %d samples at %s Hz)." % (len(d["pcm"]) * 3 // 8, d.get("rate")))
                u = utts.setdefault(d.get("utt"), {"pcm": {}, "t": time.time()})
                u["pcm"][int(d.get("seq") or 0)] = np.frombuffer(base64.b64decode(d["pcm"]), np.int16)
                if not d.get("final"):
                    continue
                pcm = np.concatenate([u["pcm"][k] for k in sorted(u["pcm"])]).astype(np.float32) / 32768.0
                utts.pop(d.get("utt"), None)
                dur = len(pcm) / 16000.0
                rms = float(np.sqrt(np.mean(pcm ** 2))) if len(pcm) else 0.0
                if dur < 0.35 or rms < 0.002:
                    ctx.log("(not transcribed: %.2f s, level %.4f: too short or too quiet)" % (dur, rms))
                    continue
                S.stt_q.put((pcm, dur, time.time()))         # transcribed in its own thread: the loop stays free
            ended = False
            for m in ctx.messages("patient_control") or []:
                d = m.get("data", m) if isinstance(m, dict) else m
                if not isinstance(d, dict):
                    continue
                got = True
                if d.get("interrupted"):
                    S.interrupted(str(d["interrupted"]), str(d.get("heard") or ""))
                if d.get("picture"):                     # a picture shared in the call
                    url = str(d["picture"])
                    data = url.split(",", 1)[1] if url.startswith("data:") else url
                    text = str(d.get("text") or "").strip()[:2000] or SHOWS[S.lang["code"]]
                    ctx.log("Picture shared (%d KB)%s" % (len(data) * 3 // 4096, ": " + text if d.get("text") else ""))
                    S.user_turn(text, "picture", image=data)
                elif d.get("text") and d.get("spoken"):  # what the trainee said, heard by Whisper in the browser
                    text = str(d["text"]).strip()[:2000]
                    if not text or HALLUCINATIONS.match(text):
                        ctx.log("(ignored: %r)" % text)
                        continue
                    if time.time() < S.play_until and BACKCHANNEL.match(text):
                        ctx.log("(backchannel while the patient talks: %r)" % text)
                        continue
                    mode = S.look_mode.lower()
                    image = S.picture() if mode.startswith("every") or (mode.startswith("when") and LOOK[S.lang["code"]].search(text)) else None
                    stt_s = float(d.get("stt_s") or 0)
                    ctx.log("Trainee (%.1f s audio, STT in the browser %.2f s): %s" % (float(d.get("secs") or 0), stt_s, text))
                    S.user_turn(text, "voice", image=image, t_end=time.time(), stt_s=stt_s)
                elif d.get("text"):
                    text = str(d["text"])[:2000]
                    mode = S.look_mode.lower()
                    image = S.picture() if mode.startswith("every") or (mode.startswith("when") and LOOK[S.lang["code"]].search(text)) else None
                    S.user_turn(text, "typed", image=image)
                if d.get("end"):
                    ended = True
            if ended:
                end_reason = "ended by the trainee"
                break
            if time.time() - last_beat > 5:
                last_beat = time.time()
                ctx.progress(min(99, 100 * (time.time() - S.t0) / (minutes * 60)), "%d turns" % len(S.turns))
            if not got:
                time.sleep(0.04)
        S.stop = True
        if S.gen:
            S.gen["cancel"] = True
        th.join(timeout=10)
        S.save()
    finally:
        S.stop = True
        if S.local and S.llm is not None:
            S.llm.close()                        # the model's process ends here: nothing stays on the worker
        ctx.telemetry("patient", {"type": "ended", "reason": end_reason, "t": time.time()})
        scrub_inbox(ctx)
    ctx.log("Session ended (%s): %d turns." % (end_reason, len(S.turns)))
    firsts = [r["first_sound_s"] for r in S.turns if r.get("first_sound_s") is not None]
    return {"turns": len(S.turns), "minutes": round((time.time() - S.t0) / 60, 1), "ended": end_reason,
            "interruptions": sum(1 for r in S.turns if r.get("interrupted")),
            "median_reply_latency_s": round(sorted(firsts)[len(firsts) // 2], 2) if firsts else None,
            "model": getattr(S.llm, "model", "LLM block"), "llm_tokens": S.llm.tokens if S.llm is not None else 0}
