# Virtual patient call

The whole video call with the virtual patient: lobby, a checklist while it gets ready, the patient with lip sync, your camera picture-in-picture and the call controls

Put it on the page, wire the session block's Live (through a Telemetry block, channels patient,camera_request, every 0.2 s) into Live. Choose the patient and press Start session: the run starts, EsaSim asks once for your camera and microphone (a camera button in the view), a checklist shows what is getting ready, then the call starts. Controls: microphone and camera (with device menus), share a picture (a snapshot or a file: the patient sees it), record the call (webm in the run's results), captions, chat and transcript, settings, End. Needs avatar/female.glb, male.glb, viseme-model.bin and vp-vendor.js in the project's assets (Maintenance · Make the face). Avatars: Microsoft Rocketbox (MIT) through Talking Avatar (MIT), lip sync by its viseme model.

An [EsaSim](https://esacode.com/) blueprint block: a view that draws in the browser, in JavaScript (`frontend.js`, `function render(ctx)`).

| | |
|---|---|
| Block | `ws-virtual-patient` · version 39 |
| Workspace | Gianluca De Novi's workspace |
| Author | Gianluca De Novi |

## Inputs

| Port | Type | Description |
|---|---|---|
| `live` Live | Stream | The session block's telemetry (channels patient and camera_request), through a Telemetry block read every 0.2 s |

## Settings

| Key | Type | Default | Description |
|---|---|---|---|
| `session_node` Session node | text | `"session"` | The id of the session block's node: Start session sets its settings for the run |
| `interrupt_ms` Talk over the patient for (ms) | number | `350` | How long you speak over the patient before they stop (a quick mm-hm does not stop them) |

## Use it in EsaSim

In a workspace, open **Projects > Blocks > New block**, choose this kind of block, copy the ports and settings above and paste the code; or ask an AI assistant connected to EsaSim (MCP) to create it from this folder.
