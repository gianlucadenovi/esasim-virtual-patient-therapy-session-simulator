# Virtual patient transcript or log

A dialog beside the virtual patient call: the live transcript (who said what, affect, interruptions) or the session's log and checklist

Wire the session block's Live through a Telemetry block (channels transcript,log,patient, every 1 s). Transcript: the conversation as it happens, with Copy and Download (Markdown). Log: what the session block does, with the checklist steps.

An [EsaSim](https://esacode.com/) blueprint block: a view that draws in the browser, in JavaScript (`frontend.js`, `function render(ctx)`).

| | |
|---|---|
| Block | `ws-virtual-patient-transcript-or-log` · version 4 |
| Workspace | Gianluca De Novi's workspace |
| Author | Gianluca De Novi |

## Inputs

| Port | Type | Description |
|---|---|---|
| `live` Live | Stream | The session block's telemetry (channels transcript, log, patient) |

## Settings

| Key | Type | Default | Description |
|---|---|---|---|
| `mode` Shows | select | `"Transcript"` |  |

## Use it in EsaSim

In a workspace, open **Projects > Blocks > New block**, choose this kind of block, copy the ports and settings above and paste the code; or ask an AI assistant connected to EsaSim (MCP) to create it from this folder.
