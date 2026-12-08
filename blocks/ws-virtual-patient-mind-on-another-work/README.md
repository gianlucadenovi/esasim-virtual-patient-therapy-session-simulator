# Virtual patient mind (on another worker)

The patient's mind on a worker of its own: linked to the session block (ctx.peer), it measures its GPUs, loads the model the session asks for on the card it chose and answers it

Put it in the same flow as Virtual patient session, with no wire between them (they must run at the same time), and give the run two workers. The session decides: with several GPUs on its own worker it does not need this block, which then ends at once; with one GPU it sends the patient's mind here when this block is on another machine. Without a second worker this block waits and ends quietly.

An [EsaSim](https://esacode.com/) blueprint block: it runs on a worker, in Python (`backend.py`, `def run(ctx)`).

| | |
|---|---|
| Block | `ws-virtual-patient-mind-on-another-work` · version 10 |
| Workspace | Gianluca De Novi's workspace |
| Author | Gianluca De Novi |
| Runs on | NVIDIA GPU |

## Outputs

| Port | Type | Description |
|---|---|---|
| `result` What it did | Metrics (json) |  |

## Settings

| Key | Type | Default | Description |
|---|---|---|---|
| `session_node` Session node | text | `"session"` | The node id of the Virtual patient session block in this flow |
| `hf_token` Hugging Face token (empty = the one in your profile) | secret | (secret) |  |

## Use it in EsaSim

In a workspace, open **Projects > Blocks > New block**, choose this kind of block, copy the ports and settings above and paste the code; or ask an AI assistant connected to EsaSim (MCP) to create it from this folder.
