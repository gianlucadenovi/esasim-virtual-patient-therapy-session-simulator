# Virtual patient · test the photo faces

Checks each patient's photo for MuseTalk (face box, blended area) and makes it speak a test sentence; measures speed and GPU memory

An [EsaSim](https://esacode.com/) blueprint block: it runs on a worker, in Python (`backend.py`, `def run(ctx)`).

| | |
|---|---|
| Block | `ws-virtual-patient-test-the-photo-faces` · version 11 |
| Workspace | Gianluca De Novi's workspace |
| Author | Gianluca De Novi |
| Runs on | NVIDIA GPU |

## Inputs

| Port | Type | Description |
|---|---|---|
| `photos` Photos | Files (png, jpg, jpeg, webp) | avatar/photo/<patient>.png from the project's assets (marco, giulia, luca, sara) |

## Outputs

| Port | Type | Description |
|---|---|---|
| `checks` Checks | Files (jpg) | check-<name>.jpg: the face box and the blended area; mouth-<name>.jpg: six frames of the mouth |
| `videos` Videos | Files (webm) | talk-<name>.webm: the photo speaking a sentence, with sound |
| `speed` Speed | Metrics (json) | Frames per second, the size of the live video pieces, GPU memory |

## Use it in EsaSim

In a workspace, open **Projects > Blocks > New block**, choose this kind of block, copy the ports and settings above and paste the code; or ask an AI assistant connected to EsaSim (MCP) to create it from this folder.
