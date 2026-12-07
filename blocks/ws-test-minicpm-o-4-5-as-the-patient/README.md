# Test MiniCPM-o 4.5 as the patient

One model hears the therapist, answers in role and speaks with a cloned voice: memory, latency, text and audio, English and Italian

An [EsaSim](https://esacode.com/) blueprint block: it runs on a worker, in Python (`backend.py`, `def run(ctx)`).

| | |
|---|---|
| Block | `ws-test-minicpm-o-4-5-as-the-patient` · version 3 |
| Workspace | Gianluca De Novi's workspace |
| Author | Gianluca De Novi |
| Runs on | NVIDIA GPU |

## Outputs

| Port | Type | Description |
|---|---|---|
| `audio` Audio | Files (wav) |  |
| `transcript` Transcript | Text (md) |  |
| `speed` Speed | Items (json) |  |

## Use it in EsaSim

In a workspace, open **Projects > Blocks > New block**, choose this kind of block, copy the ports and settings above and paste the code; or ask an AI assistant connected to EsaSim (MCP) to create it from this folder.
