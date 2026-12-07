# Test the driven photo face

A photo face with our own motion on top of Ditto/LivePortrait: blinks, gaze, brows and mouth from the emotion, head drift and nods; four emotions and listening

An [EsaSim](https://esacode.com/) blueprint block: it runs on a worker, in Python (`backend.py`, `def run(ctx)`).

| | |
|---|---|
| Block | `ws-test-the-driven-photo-face` · version 1 |
| Workspace | Gianluca De Novi's workspace |
| Author | Gianluca De Novi |
| Runs on | NVIDIA GPU |

## Inputs

| Port | Type | Description |
|---|---|---|
| `photos` Photos | Files (png, jpg, jpeg, webp) |  |

## Outputs

| Port | Type | Description |
|---|---|---|
| `videos` Videos and sheets | Files (mp4, jpg) |  |
| `speed` Speed | Items (json) |  |

## Settings

| Key | Type | Default | Description |
|---|---|---|---|
| `photos` Photos (names) | text | `"giulia"` |  |
| `voice` Voice (Kokoro) | text | `"af_heart"` |  |
| `motion` Head motion (x) | number | `1.3` |  |

## Use it in EsaSim

In a workspace, open **Projects > Blocks > New block**, choose this kind of block, copy the ports and settings above and paste the code; or ask an AI assistant connected to EsaSim (MCP) to create it from this folder.
