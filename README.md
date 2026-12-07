<!-- esasim: cover -->
![Virtual patient: therapy session simulator](assets/cover.svg)
<!-- /esasim: cover -->

# Virtual patient: therapy session simulator

A video call with a simulated client, for training psychologists. The patient is a 3D person who listens, answers in their own voice with lip sync and facial expressions, reacts to how you conduct the session, and stops talking the moment you speak. You see yourself picture-in-picture, like in any video call. At the end you get the transcript, with the patient's affect at each turn, where you interrupted, and the timings.

**For training and research, not for clinical use.** The patients are fictional; the model plays them.

## Run a session

1. Once: run **Maintenance · Make the face**. It puts the avatars, the lip-sync model and the view's library in the assets (`avatar/`).
2. Open **1 · Therapy session (video call)** and go to its View. You don't need to press Run.
3. In the call, choose the patient, the language, how open they are and the model. Then press **Start session**.
4. EsaSim asks once for your camera and microphone with a camera button in the view. Allow it and your camera appears picture-in-picture.
5. A checklist shows what is getting ready: the run, the worker, your camera and microphone, Whisper, Kokoro, the patient's mind (with download progress the first time) and the warm-up. When it is done, the patient joins the call. Say hello. Headphones help.
6. **End** stops the session. The transcript is in the **Transcript** dialog (Copy, Download) and in the run's results (`session.md`, `turns.jsonl`).

## The call

- **Microphone and camera**: buttons with device menus. M and V toggle them. With the camera off, the session keeps your microphone only.
- **Share a picture**: a snapshot of your camera or an image file. The patient sees it and reacts. Saying "look at this" / "guarda" also shows them a frame.
- **Record**: the call as you see and hear it, saved as a webm in the run's results.
- **Captions, chat and transcript** (you can also type to the patient), **settings** (volume, voice sensitivity, the pause that ends your turn, self-view, devices), and **End**.
- **Interruptions**: when you keep talking for 0.35 s, the patient's voice stops, the model stops writing, and the session knows what you heard. A quick "mm-hm" does not stop the patient.
- The **Log** dialog shows what the session block does, step by step.

## How it works

| Part | Block | What |
|---|---|---|
| The call | **Virtual patient call** (view) | Lobby, checklist, the avatar (Microsoft Rocketbox bust; lip sync from the Talking Avatar viseme model run in the browser on the patient's own voice; affect, gaze, blinks, nods), your camera, voice detection, controls |
| Speech to text | **Virtual patient session** | Whisper large-v3-turbo (English or Italian) |
| The patient's mind | **Local model** library, inside the session block | A small open vision-language model from Hugging Face: Qwen3-VL 2B/4B/8B, Qwen3.5 4B, Gemma 4 E2B/E4B, or any image-text-to-text id. *Auto* picks the 4B on a GPU with 14 GB or more and the 2B below. It runs in a child process of the session, with no server, and nothing stays on the worker afterwards. Or wire an LLM block in. |
| The patient's voice | session block | Kokoro 82M, sentence by sentence, as small MP3s |
| Dialogs | **Virtual patient transcript or log** (view) | The live transcript, or the session's log |

## The Local model library (`ws-local-model`)

A function block that any block can hold: `ctx.parts["mind"].Client(model="Qwen3-VL 4B Instruct", log=ctx.log)`, then `.chat(messages, system=...)` (the same messages as `ctx.llm.chat`), `.stream(...)`, `.cancel()` and `.close()`. Transformers 5 is installed once per worker into a private folder that only the model's process sees. PyTorch is the worker's own.

## Patients

- **Marco, 34**: low mood after losing his job. He has a passive death wish that he reveals only if asked well (practice for risk assessment).
- **Giulia, 27**: panic attacks, avoidance, health worries.
- **Luca, 45**: anger, sent by his employer, defensive.
- **Sara, 19**: social anxiety, very brief answers.
- **Custom** (in the session block's settings): write your own case. Mark with *(hidden)* what comes out only with rapport.

## Needs

- EsaSim with camera and microphone access for workspace views (on staging first).
- A worker whose account can use its NVIDIA GPU. An 8 GB card runs Whisper, Kokoro and the 2B model; 16 GB runs the 4B. On a CPU it works, but slowly.
- Credits: avatars from Microsoft Rocketbox (MIT) through Talking Avatar by InterviewFlowAI (MIT), whose viseme model drives the lip sync; three.js (MIT); Whisper (MIT); Kokoro 82M (Apache-2.0); Qwen3-VL / Qwen3.5 (Apache-2.0); Gemma 4 (Apache-2.0).

<!-- esasim: files of the project -->

---

An [EsaSim](https://esacode.com/) project of the workspace Gianluca De Novi's workspace (Research).

### Blueprints in this repository

- [1 · Therapy session (video call)](blueprints/1-therapy-session-video-call.json) · 8 blocks · version 20
- [Maintenance · Make the face](blueprints/maintenance-make-the-face.json) · 1 block · version 1
- [Maintenance · Test the photo faces](blueprints/maintenance-test-the-photo-faces.json) · 2 blocks · version 1
- [Test · Ditto talking heads](blueprints/test-ditto-talking-heads.json) · 2 blocks · version 2
- [Test · Driven photo face](blueprints/test-driven-photo-face.json) · 2 blocks · version 1
- [Test · MiniCPM-o 4.5 as the patient](blueprints/test-minicpm-o-4-5-as-the-patient.json) · 1 block · version 1
- [Test · Session warm-up with the photo face](blueprints/test-session-warm-up-with-the-photo-face.json) · 2 blocks · version 10
- [Test · worker probe](blueprints/test-worker-probe.json) · 1 block · version 1

### Workspace blocks it uses

- [Virtual patient session](blocks/ws-virtual-patient-session) · version 130
- [Virtual patient mind (on another worker)](blocks/ws-virtual-patient-mind-on-another-work) · version 9
- [Virtual patient call](blocks/ws-virtual-patient) · version 39
- [Virtual patient transcript or log](blocks/ws-virtual-patient-transcript-or-log) · version 4
- [Virtual patient · make the face](blocks/ws-virtual-patient-make-the-face) · version 6
- [Virtual patient · test the photo faces](blocks/ws-virtual-patient-test-the-photo-faces) · version 11
- [Test Ditto talking heads](blocks/ws-test-ditto-talking-heads) · version 6
- [Test the driven photo face](blocks/ws-test-the-driven-photo-face) · version 1
- [Test MiniCPM-o 4.5 as the patient](blocks/ws-test-minicpm-o-4-5-as-the-patient) · version 3
- [Worker probe (temporary)](blocks/ws-worker-probe-temporary) · version 1

### Assets

The files the project's views draw with (3D models, textures, sounds), in [assets/](assets/):

- [avatar/AVATARS-LICENSE.txt](assets/avatar/AVATARS-LICENSE.txt) · 1.4 KB
- [avatar/face.bin.gz](assets/avatar/face.bin.gz) · 349 KB
- [avatar/female.glb](assets/avatar/female.glb) · 802 KB
- [avatar/male.glb](assets/avatar/male.glb) · 997 KB
- [avatar/photo/giulia.jpg](assets/avatar/photo/giulia.jpg) · 2.2 MB
- [avatar/photo/luca.jpg](assets/avatar/photo/luca.jpg) · 2.3 MB
- [avatar/photo/marco.jpg](assets/avatar/photo/marco.jpg) · 2.3 MB
- [avatar/photo/sara.jpg](assets/avatar/photo/sara.jpg) · 2.1 MB
- [avatar/viseme-model.bin](assets/avatar/viseme-model.bin) · 1,016 KB
- [avatar/vp-vendor.js](assets/avatar/vp-vendor.js) · 75 KB

Keys pasted in blocks (secret settings) are not saved here, nor are the team and the results of runs.
