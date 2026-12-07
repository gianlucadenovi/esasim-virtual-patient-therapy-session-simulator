# Test Ditto talking heads

Tests Ditto (whole-face talking head from one photo, PyTorch, any OS) on this worker: quality videos and real-time speed

An [EsaSim](https://esacode.com/) blueprint block: it runs on a worker, in Python (`backend.py`, `def run(ctx)`).

| | |
|---|---|
| Block | `ws-test-ditto-talking-heads` · version 6 |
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
| `videos` Videos | Files (mp4) |  |
| `speed` Speed | Items (json) |  |

## Settings

| Key | Type | Default | Description |
|---|---|---|---|
| `max_photos` Photos to test | number | `2` |  |

## Use it in EsaSim

In a workspace, open **Projects > Blocks > New block**, choose this kind of block, copy the ports and settings above and paste the code; or ask an AI assistant connected to EsaSim (MCP) to create it from this folder.
