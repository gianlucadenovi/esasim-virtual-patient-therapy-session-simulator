# Virtual patient session

A live spoken therapy session with a simulated client: Whisper listens (in the browser), a local model plays the case with affect, Kokoro speaks, the patient's photo lives and talks; interruptions, tr

Start it from the Virtual patient call view (Start session): the view sets the patient, language, openness and model. Its Live telemetry goes through a Telemetry block (channels patient,camera_request, every 0.2 s) to the call view, and through a second one (channels transcript,log,patient, every 1 s) to the Transcript and Log views. The patient's mind is by default a small open model run inside this block (Qwen3-VL, Qwen3.5 or Gemma 4: downloaded once, run in a child process that ends with the session, nothing stays on the worker); Auto picks the one that fits the GPU. Or choose "LLM block" and wire one into Model. While it gets ready it sends a checklist (worker, Whisper, Kokoro, the model with download progress, warm-up). End in the view writes the transcript.

An [EsaSim](https://esacode.com/) blueprint block: it runs on a worker, in Python (`backend.py`, `def run(ctx)`).

| | |
|---|---|
| Block | `ws-virtual-patient-session` · version 160 |
| Workspace | Gianluca De Novi's workspace |
| Author | Gianluca De Novi |
| Runs on | Any worker, NVIDIA GPU |

## Inputs

| Port | Type | Description |
|---|---|---|
| `llm` Model (optional) | Model | Only with Patient's mind = LLM block Optional. |
| `photos` Photos (optional) | Files (png, jpg, jpeg, webp) | The patients' photos (avatar/photo/<name>.png from the project's assets): the one named like the patient speaks with MuseTalk Optional. |

## Outputs

| Port | Type | Description |
|---|---|---|
| `transcript` Transcript | Text (md) | session.md: who said what, with affect, interruptions and pictures |
| `turns` Turns | Items (jsonl) | turns.jsonl: one record per turn with timings (STT, model, first sound), tokens, interruptions |

## Settings

| Key | Type | Default | Description |
|---|---|---|---|
| `language` Language | select | `"English"` |  |
| `patient` Patient | select | `"Marco, 34 · low mood after losing his job"` |  |
| `case` Case (custom, or more about the chosen one) | prompt | `""` | Who the patient is, what happened, how they talk; mark with (hidden) what they reveal only with rapport. Starting with [[replace]] it takes the place of the chosen patient's built-in case (the call's Edit case button does this) |
| `name` Patient's name (empty = the case's) | text | `""` |  |
| `difficulty` How open the patient is | select | `"Ambivalent"` |  |
| `face` Patient's face | select | `"Photo, driven (the whole face lives)"` | Driven photo: the patient's photo in avatar/photo/ with blinks, gaze, emotion and head motion (Ditto + our motion; about 2 GB of an NVIDIA GPU). FlashHead Lite: a video model draws the whole face and head from the voice (512 x 512; 5.5 GB of GPU memory, so on an 8 GB card the patient's mind must run |
| `emotion_strength` Emotions on the face (strength) | number | `1.6` | How strongly the mood of each reply shows on brows, eyes and mouth of the driven photo face (Ditto): 0 a neutral face, 0.8 subtle, 1.6 normal, 2.4 strong. FlashHead Lite takes its expression from the voice and ignores this |
| `gpus` GPUs | select | `"Auto (the best available)"` | Every card is measured at the start (free memory, compute, memory speed, link to the CPU), here and on the second worker. The face and the voice go to the card here that draws the face fastest; the patient's mind to the card where the largest model fits and writes fastest. Auto: anywhere; Several GP |
| `mind_node` Mind block on the other worker (node) | text | `"mind"` | The node id of the 'Virtual patient mind (on another worker)' block in this flow, for several workers |
| `mind` Patient's mind | select | `"Local model (in this block)"` |  |
| `local_model` Local model | select | `"Auto (fits the GPU)"` | All read images. Gated models (Gemma 3) use the Hugging Face token of your profile. Auto: the largest Qwen3-VL Instruct that fits the GPU it gets. Small ones for little GPU memory: Qwen3.5 0.8B, LFM2.5-VL 450M. MiniCPM-V 4.7 35B-A3B is for large cards |
| `thinking` Let the model think before answering | bool | `false` | Off (default): the patient answers at once. On: models that can think (Qwen3.5, Gemma 4, Qwen3-VL Thinking) think first; their thoughts are never spoken. Better replies, a slower start: for big, fast GPUs |
| `auto_quant` Auto-quantisation (shrink the model to fit) | bool | `true` | On: 16 bits if the model fits in the GPU memory left, else shrunk while loading. Off: always 16 bits (best replies; a model too big then fails to load) |
| `local_repo` Other model (Hugging Face id) | text | `""` | An image-text-to-text model, e.g. Qwen/Qwen3-VL-4B-Instruct |
| `hf_token` Hugging Face token (empty = the one in your profile) | secret | (secret) |  |
| `voice` Voice (Kokoro; empty = the case's) | text | `""` | English: am_michael, am_adam, af_sky, af_bella, af_heart, af_nicole, bm_george, bf_emma; two blended: af_sky,af_bella · Italian: im_nicola, if_sara |
| `speed` Speaking speed | number | `1` |  |
| `stt` Speech to text | select | `"In the browser (Whisper; only text is sent)"` | In the browser: Whisper runs on the trainee's computer (WebGPU) and the session gets text; a browser without it sends sound, and Whisper small loads here |
| `look` Pictures from the camera | select | `"When asked to look"` | The patient sees one frame of your webcam with your turn |
| `opening` The patient speaks first | bool | `false` |  |
| `minutes` Longest session (minutes) | number | `50` |  |
| `temperature` Temperature | number | `0.8` |  |
| `max_tokens` Longest reply (tokens) | number | `220` |  |
| `voice_channel` Voice channel (from the call view) | text | `"voice"` |  |
| `camera_channel` Camera channel (from the call view) | text | `"camera"` |  |

## Use it in EsaSim

In a workspace, open **Projects > Blocks > New block**, choose this kind of block, copy the ports and settings above and paste the code; or ask an AI assistant connected to EsaSim (MCP) to create it from this folder.
