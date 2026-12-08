<!-- esasim: cover -->
![Virtual patient: therapy session simulator](assets/cover.jpg)
<!-- /esasim: cover -->

<div align="center">

<!-- Banner: the project's cover shows above; to use another picture, upload banner.png under Data › Readme pictures. -->

# Virtual patient: therapy session simulator

**A video call with a simulated client, for training psychologists. You speak, the patient listens, answers in their own voice with a face that talks, reacts to how you conduct the session, and stops the moment you speak over them. Everything runs on your own workers, and the conversation never leaves them.**

![type](https://img.shields.io/badge/type-Research-blue) ![language](https://img.shields.io/badge/language-Python-3776AB) ![runs on](https://img.shields.io/badge/runs%20on-NVIDIA%20%7C%20CPU-6f42c1) ![models](https://img.shields.io/badge/models-Whisper%20%C2%B7%20Qwen%20%C2%B7%20Kokoro%20%C2%B7%20Ditto%20%C2%B7%20FlashHead-yellow) ![languages](https://img.shields.io/badge/languages-English%20%7C%20Italiano-2ea44f) [![made with](https://img.shields.io/badge/made%20with-EsaSim-0b7285)](https://esacode.com/)

</div>

> **For training and research, not for clinical use.** The patients are fictional; a language model plays them.

## Overview

You open a call, choose a patient, a language and how open they are, and press **Start session**. A checklist shows each piece getting ready and where it runs. Then the patient joins: you talk as you would in a first session, and they answer in character. You see yourself picture-in-picture, like in any video call. At the end you have the transcript with the patient's mood at each turn, where you interrupted, and the timings.

**One turn of the conversation:**

| Step | What does it | Where it runs |
|---|---|---|
| 1. You speak | Voice detection in the call, then **Whisper** writes it down | your browser (WebGPU); a worker when the browser cannot |
| 2. The patient thinks | A small open model plays the case and starts each reply with a mood tag such as `[ashamed 0.5]` | the worker's GPU, or an LLM block |
| 3. The patient speaks | **Kokoro 82M** turns the reply into speech | the worker's GPU |
| 4. The face talks | **Ditto** or **FlashHead Lite** animates the patient's photo from the voice; or a 3D avatar is drawn in the browser | the worker's GPU, or your browser |
| 5. You see and hear it | Sound and video arrive in pieces of about a second and play in the call | your browser |

A **round-trip timer** in the call shows the seconds from the end of your turn to the patient's first sound.

> **Status (7 Dec 2026):** sessions run end to end on one RTX 3070 (8 GB) with the Ditto photo face and Qwen3.5 0.8B: the patient's first sound comes 5 to 9 seconds after your turn, with lips. The face is drawn at about 8 frames a second there, so it looks choppy. FlashHead Lite draws 20 to 22 frames a second on the same card but leaves almost no memory for the patient's mind; it has loaded in a session but has not yet spoken a reply in a live call. See *Notes*.

## Flows

- **1 · Therapy session (video call)**: the call itself. Open its **View**; you never need to press Run. The **Virtual patient call** starts and controls the **Virtual patient session** on a GPU worker; two dialogs show the live **Transcript** and the session's **Log**.
- **Maintenance · Make the face**: run once. It puts the 3D avatars, the lip-sync model and the view's library in the project's assets (`avatar/`).
- **Maintenance · Test the photo faces**: run once per new photo in `avatar/photo/`: checks each one and makes it say a sentence.
- **Test · Session warm-up with the photo face**: starts a short session where the patient speaks first, to check that everything fits on the GPU and how fast the first reply is.
- **Test · FlashHead Lite benchmark**: loads the FlashHead Lite face part on a worker, animates a photo with a few seconds of speech and a listening loop, and reports frames per second and GPU memory.
- **Test · Ditto talking heads** and **Test · Driven photo face**: Ditto on the patients' photos, alone and with our facial motion on top (emotions and listening).
- **Test · MiniCPM-o 4.5 as the patient**: one speech-to-speech model as ears, mind and voice (an experiment; not used by the call).

## The call

| Area | What it does |
|---|---|
| **Lobby** | Patient (with **Edit case**), language, how open they are, the **Face**, **Emotions** (how strongly the mood shows on the face), the **Patient's mind**, auto-quantisation, thinking, and how the GPUs are used. |
| **Checklist** | Each piece as it gets ready: the run, the worker, your camera and microphone, Whisper, Kokoro, the patient's mind and the face. Under each step: **where** it loads (worker and card) and **how long** it took; downloads and loading show progress. |
| **The patient** | The talking photo (or the 3D avatar), captions, and a listening loop while they are silent. |
| **Round-trip timer** | Seconds from the end of your turn to the patient's first sound: green under 2.5 s, amber under 5 s, red above. |
| **Memory details** | GPU and RAM of each worker the session uses, piece by piece. |
| **Microphone and camera** | Buttons with device menus; **M** and **V** toggle them. With the camera off the session keeps your microphone only. |
| **Share a picture** | A snapshot of your camera or an image file: the patient sees it and reacts. Saying "look at this" / "guarda" also shows them a frame. |
| **Record** | The call as you see and hear it, as a webm. When it stops, EsaSim asks whether to download it or keep it in a dataset: choose **Download** to keep it only on your computer. |
| **Captions, chat, transcript** | You can also type to the patient. The chat and the transcript start empty at every session. |
| **Interruptions** | Keep talking for 0.35 s and the patient's voice stops, the model stops writing, and the session knows what you heard. A quick "mm-hm" does not stop them. |
| **End** | Stops the session and writes the transcript on the worker (see *Privacy*). |

## Patients

| Patient | Case | Mood they start in |
|---|---|---|
| **Marco, 34** | Low mood after losing his job; a passive death wish he reveals only if asked well (practice for risk assessment) | flat |
| **Giulia, 27** | Panic attacks, avoidance, health worries | anxious |
| **Luca, 45** | Anger; sent by his employer, defensive | irritated |
| **Sara, 19** | Social anxiety, very brief answers | ashamed |
| **Custom** | Your own case, written in the session block's settings; mark with *(hidden)* what comes out only with rapport | neutral |

**Edit case** in the lobby opens the selected patient's case (who they are, what happened, the *(hidden)* facts, how they talk). Your version is kept for that patient and replaces the built-in one in your sessions; **Back to the original** restores it. The rules of the role play (short turns, the mood tag, the language, how open they are) stay the session's. The name, voice and starting mood stay the patient's.

Moods the model can give a reply: neutral, sad, tearful, anxious, angry, irritated, guarded, ashamed, flat, relieved, hopeful, smiling, confused, surprised. A reply without a mood takes the patient's own.

## The faces

| Face | How it works | GPU memory | Speed on an RTX 3070 | Notes |
|---|---|---|---|---|
| **Ditto** (photo) | Ditto draws the patient's photo and moves the lips from the voice; our motion director adds blinks, gaze, brows and mouth corners from the reply's mood, head drift and nods | about 2 GB | about 8 frames a second drawn; the session draws every 2nd or 3rd frame and holds it to keep up with the voice | The only face with mood control (lobby: **Emotions** Off, Subtle, Normal or Strong). One mood per reply. |
| **FlashHead Lite** (photo) | A 1.3B video model (SoulX-FlashHead) draws the whole face and head from the voice, 512 × 512, 24 frames at a time | about 5.5 GB | 20 to 22 frames a second (25 is real time) | No mood control: expression comes from the voice only. Runs in a process of its own with its own packages. |
| **3D avatar** | A Rocketbox bust drawn in the browser, lip sync from a viseme model run on the patient's voice | none | real time | Works without a GPU for the face. |

The photos are in the project's assets under `avatar/photo/`, one per patient, named like the patient.

## The patient's mind

All are open models from Hugging Face, loaded by the **Local model** part inside the session. *Auto* picks the largest Qwen3-VL that fits the memory left on the card.

| Model | Weights in 16 bits | Notes |
|---|---|---|
| **Qwen3-VL 2B / 4B / 8B Instruct** | 4.3 / 8.9 / 17.5 GB | The default family |
| **Qwen3.5 0.8B / 2B / 4B** | 1.7 (measured) / about 4.6 / 9.3 GB | Can think first if you tick the box |
| **LFM2.5-VL 450M / 1.6B / 3B** | about 0.9 / 3.3 / 6.2 GB | The 450M is the smallest here: simple replies |
| **Qwen2.5-VL 3B / 7B** | 7.5 / 16.6 GB | |
| **InternVL3 2B** | 4.2 GB | |
| **Gemma 4 E2B / E4B**, **Gemma 3 4B** | 10.0 / 16.0 / 8.6 GB | Gemma 3 needs a Hugging Face token |
| **MiniCPM-V 4.7 1B / 35B-A3B** | 3.1 GB (measured) / about 72 GB | Added, not yet tested; the 35B is for large cards |
| **Other** | — | Any image-text-to-text model id |
| **LLM block** | — | Wire an LLM block into the session's *Model* input and set *Patient's mind* to *LLM block*: an EsaSim model, a provider with your key, or your own server |

**When it does not fit.** If the chosen model does not fit next to a photo face, the session keeps the face and steps down to a smaller model (Qwen3-VL 2B, then Qwen3.5 0.8B, then LFM2.5-VL 450M) and says so in the call; only if none fits does it fall back to the 3D avatar. On a Windows worker a model must fit in 16 bits there: the shrunk (quantised) models slow to about one piece a second as a conversation grows. On Linux, auto-quantisation shrinks a model that does not fit in 16 bits while loading.

## Where each piece runs

At the start of a session every card is measured (free memory, compute, memory speed, link to the processor) and the pieces are placed:

- the **face and the voice** go to the card that draws the face fastest;
- the **patient's mind** goes to the card where the largest model fits and writes fastest;
- **GPUs** in the lobby: *Auto*, *Several GPUs on this worker*, *Several workers*, or *One GPU*.

A card with a slow link to the processor (mining cards such as the CMP 100-210, 0.2 GB/s) cannot draw the photo face in real time: the session says so in the call and asks you to put the Session block on another worker.

## What you need

- EsaSim with camera and microphone access for workspace views.
- A worker with an **NVIDIA GPU** whose account can use it. As a guide, with the Ditto face:

  | GPU memory | What fits |
  |---|---|
  | 8 GB | Ditto, Kokoro and a small mind (Qwen3.5 0.8B, LFM2.5-VL 1.6B) in 16 bits |
  | 16 GB | Ditto with Qwen3-VL 4B; or FlashHead Lite with Qwen3-VL 2B |
  | 24 GB or more | FlashHead Lite with Qwen3-VL 4B or 8B |

  The 16 GB and 24 GB rows are worked out from the sizes above, not measured.
- A browser with WebGPU for speech to text in the browser (Chrome or Edge). Without it the session loads Whisper on the worker.
- Internet from the worker the first time: Hugging Face for the weights (Ditto about 2 GB, FlashHead Lite about 6 GB, the mind as in the table), GitHub for Ditto's and FlashHead's code, PyPI for the packages.
- A Hugging Face token in your profile (**Profile › Keys**) only for gated models (Gemma 3); it also helps with download limits.
- Headphones help: the patient does not hear themselves.

## How to run it

1. Once: run **Maintenance · Make the face**.
2. Under **Compute**, check that a GPU worker is available. If you place blocks by hand in the run panel, put the **Session** block on the worker with the fastest card.
3. Open **1 · Therapy session (video call)** and switch to **View**.
4. In the lobby choose the patient (and edit their case if you want), the language, how open they are, the **Face**, **Emotions** and the **Patient's mind**. Then **Start session**.
5. Allow the camera and microphone when EsaSim asks.
6. Watch the checklist. The first session on a worker downloads the models; later ones load in about a minute.
7. When the patient joins, say hello.
8. **End** stops the session. Copy or download the transcript from the **Transcript** dialog; a copy stays on the worker (see *Privacy*).

## What you get

- **The transcript**, in the **Transcript** dialog during and after the call: **Copy**, or **Download** as Markdown (EsaSim asks whether to download it or keep it in a dataset).
- **On the worker that ran the session**, in `<EsaSim data>/private/virtual-patient/run-<number>/`:
  - **`session.md`**: who said what, with the patient's mood, interruptions and pictures;
  - **`turns.jsonl`**: one record per turn with timings (speech to text, model, first sound), tokens and interruptions.
- The **recording** of the call, if you pressed Record (downloaded, or in the dataset you chose).
- In the run's **log**: the cards measured and where each piece was placed, the model's speed for each reply (first word, whole reply, pieces a second), the face's frame rate and the time of each of its stages, the mood of each reply, and each turn's time to first sound.
- In the run's **Results**: only technical files (the run's result summary); nothing of the conversation.

## Privacy

The conversation (what the trainee says and types, the patient's replies, pictures shared) **never goes to GitHub**:

- the transcript and the turn records are written to a private folder on the worker, outside the run's folder, so they are never among the run's results, which **Settings › Results and cache › Move results to GitHub** could copy into the project's repository;
- the messages the call sends the session (the trainee's words) are kept by the worker in the run's folder while the session runs, and the session deletes them when it ends;
- the recording and the transcript download go to your computer, or to a dataset only if you choose one;
- the patients' cases are part of the session block's code (saved to GitHub with the workspace's blocks); cases you edit in the lobby are kept in the call view's saved settings.

What stays on EsaSim's server: the run's log, which lists what the trainee said at each turn with its timings, and the live channels the call uses while it runs. Delete the run to remove its log. The private folder on the worker is cleared by hand: delete `private/virtual-patient/` in the worker's data folder.

## The parts

| Block | Kind | What it is |
|---|---|---|
| **Virtual patient call** | view | Lobby, checklist, the patient, your camera, voice detection, controls |
| **Virtual patient session** | worker block | The session: placement, speech to text when the browser cannot, the mind, the voice, the face, interruptions, transcript |
| **Local model** | part | A small open model run in a child process of the session, streamed, with nothing left on the worker. Transformers 5 is installed once per worker into a folder only that process sees |
| **Driven photo face** | part | Ditto with our motion director |
| **FlashHead Lite face** | part | SoulX-FlashHead Lite in its own process; on Windows two Linux-only pieces are replaced by plain PyTorch stand-ins |
| **Virtual patient mind (on another worker)** | worker block | The mind on a second worker of the run; waits for peer links (see *Notes*) |
| **Virtual patient transcript or log** | view | The live transcript, or the session's log |

Any block can hold the Local model part: `ctx.parts["mind"].Client(model="Qwen3.5 0.8B", log=ctx.log)`, then `.chat(messages, system=...)` (the same messages as `ctx.llm.chat`), `.stream(...)`, `.cancel()` and `.close()`.

## Models and licences

- **Whisper** (OpenAI): MIT. **Kokoro 82M**: Apache-2.0.
- **Ditto** (Ant Group): Apache-2.0. The expression offsets of our motion director follow AdvancedLivePortrait (MIT).
- **SoulX-FlashHead** (Soul AI Lab): Apache-2.0 for the code and model; its Lite VAE is under Open-RAIL-M.
- **Qwen3-VL, Qwen3.5**: Apache-2.0. **Gemma 4**: Apache-2.0. **MiniCPM-V 4.7**: Apache-2.0. **LFM2.5-VL**, **InternVL3**, **Gemma 3**, **Qwen2.5-VL**: see each model card.
- **3D avatars**: Microsoft Rocketbox (MIT) through Talking Avatar by InterviewFlowAI (MIT), whose viseme model drives the lip sync; three.js (MIT).

Check a model's current card before any commercial use. The patients' photos must be pictures you have the right to animate; do not use a real person's photo without their consent.

## Notes

**Measured (RTX 3070 8 GB, Windows worker, 7 Dec 2026)**

| What | Result |
|---|---|
| Session with Ditto + Qwen3.5 0.8B (run 1672) | First sound 4.9 to 8.8 s after the turn, with lips |
| Qwen3.5 0.8B, 16 bits | First word after 0.3 to 0.5 s; 15 to 21 pieces a second |
| Qwen3-VL 2B, 8 bits next to Ditto (run 1674) | 7 to 12 pieces a second for five replies, then 1.1 and 0.6 a second |
| Ditto, every frame / every 2nd / every 3rd | 8 / 13 / 16 to 17 frames a second; first frame after about 2.4 s |
| Ditto's stages, per drawn frame | warp about 90 ms, decode 77 to 96 ms, put-back 17 ms |
| FlashHead Lite, 4 drawing steps | 20 to 22 frames a second, about 5.5 GB; ready in 10 s once downloaded |
| FlashHead Lite, 2 or 3 drawing steps | Faster, but the face is blurred: not used |
| Loading a session (models on disk) | About a minute |

**Known issues**

- **Ditto is far from 25 frames a second on the RTX 3070.** Its two drawing stages take about 90 ms each in plain PyTorch. Half precision, a smaller picture and fewer motion steps were tried and made no difference. Ditto's published real-time speed uses TensorRT, which this Windows worker does not have.
- **Long replies start late with Ditto.** The voice waits until the face is far enough ahead to finish with the voice; the longer the reply, the longer the wait.
- **One mood per reply.** The Ditto face holds one expression for a whole reply; it does not change within it or while listening. FlashHead Lite has no mood control at all.
- **FlashHead Lite and a mind on one 8 GB card.** The face takes the card to about 7.4 GB of 8, so only the smallest mind fits next to it; that pairing is untested. With the card full, Windows spills into system memory and the face can drop to about 2 frames a second.
- **Quantised models are slow on the Windows worker.** bitsandbytes fails there (it asks for triton), and the fallback (torchao, 8 bits) slows down as the conversation grows. The session now picks a model that fits in 16 bits there.
- **The mind on a second worker does not work yet.** It needs EsaSim's peer links (`esasim_peer.py` in the platform's block runtime), which this installation does not have; the block says so in its log and ends.
- **GPU Server 1** (six CMP 100-210, 4 GB of RAM): its cards cannot draw the photo face in real time and it downloads at 1 to 3 MB/s. It went offline during a test with two sessions at once.
- **Server2 PC** is listed with a Tesla V100 the worker cannot use: a session placed there fails.
- **Tiny minds repeat and simplify.** A 0.8B model keeps the case only loosely; richer patients need a larger model or an LLM block.

**Troubleshooting**

| Symptom | What to do |
|---|---|
| The call switches to the 3D avatar | Read the message in the call: the face and the chosen mind did not fit on the card. Pick a smaller mind or the Ditto face. |
| The voice plays but the lips do not move | The log says "Face: too slow for this sentence": the card is busy or full. Close other programs using the GPU, or pick a smaller mind. |
| You speak and nothing happens (the timer does not start) | Your words did not reach the session: type a line in the chat to check the session answers, and look at the checklist's *Speech recognition* step. If the browser runs on the same PC as the worker's card, a full card can stall speech recognition in the browser. |
| Loading seems stuck | Look at the checklist line and the Log dialog: a first download can take many minutes on a slow link. Check in the run panel which worker the Session block was placed on. |
| "No NVIDIA GPU" at the start | The Session block was placed on a worker without a usable card; choose another in the run panel. |
| The patient answers after a long wait, or stops answering | Check the round-trip timer's tooltip and the log's "Model:" and "Turn" lines: they split the wait between the model, the voice and the face. Pieces a second falling to about one means the mind is too large for the card. |

**Settings of the session block** (the lobby sets most of them): language, patient, case, name, how open the patient is, face, emotions on the face (strength 0 to 3, normal 1.6), GPUs, the mind and its model, thinking, auto-quantisation, a Hugging Face id for another model, voice and speaking speed, speech to text, pictures from the camera, whether the patient speaks first, longest session (50 minutes), temperature (0.8) and longest reply (220 tokens).

**Next:** Ditto with TensorRT on a Linux or WSL2 worker; the mind on its own card or worker so FlashHead Lite can keep the RTX 3070; MiniCPM-V 4.7 tested, and its 35B model spread over two 16 GB cards; mood that changes within a reply and while listening.

---

<sub>Built with EsaSim · Local models · A patient you can talk to · For training and research, not for clinical use</sub>

<!-- esasim: files of the project -->

---

An [EsaSim](https://esacode.com/) project of the workspace Gianluca De Novi's workspace (Research).

### Blueprints in this repository

- [1 · Therapy session (video call)](blueprints/1-therapy-session-video-call.json) · 8 blocks · version 20

### Workspace blocks it uses

- [Virtual patient session](blocks/ws-virtual-patient-session) · version 160
- [Virtual patient mind (on another worker)](blocks/ws-virtual-patient-mind-on-another-work) · version 10
- [Virtual patient call](blocks/ws-virtual-patient) · version 48
- [Virtual patient transcript or log](blocks/ws-virtual-patient-transcript-or-log) · version 4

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
- [covers/57bd5db8-2854-4a30-a796-26a84562efc4.png](assets/covers/57bd5db8-2854-4a30-a796-26a84562efc4.png) · 680 KB

Keys pasted in blocks (secret settings) are not saved here, nor are the team and the results of runs.
