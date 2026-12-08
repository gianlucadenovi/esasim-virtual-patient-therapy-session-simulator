# ── EsaSim block ──────────────────────────────────────────────────────
# Virtual patient mind (on another worker) (ws-virtual-patient-mind-on-another-work) · version 10 · worker block, Python: def run(ctx)
# The patient's mind on a worker of its own: linked to the session block (ctx.peer), it measures its GPUs, loads the model the session asks for on the card it chose and answers it
# Workspace: Gianluca De Novi's workspace · Author: Gianluca De Novi
# Saved: 2026-12-07
#
# Inputs   ctx.inputs["id"] is a list of files: .path .name .size .read_text() .read_json()
#   (none)
# Outputs  ctx.output("id", "name.ext") is the path to write; ctx.write_json / ctx.write_text
#   result      Metrics (json)            What it did
#   telemetry   Live telemetry            ctx.telemetry("channel", data) while it runs
# Inner    ctx.parts["id"]: the blocks this one holds (.params, .make(...) for sensors and actuators, .run(...) for blocks, and their functions)
#   mind        Patient's mind (local model) ·ws-local-model v38
# Settings ctx.params["key"]
#   session_node text      Session node = "session"
#   hf_token    secret    Hugging Face token (empty = the one in your profile) = (environment variable ESASIM_SECRET_HF_TOKEN; else the…
# Runs on  NVIDIA GPU. Return a dict to fill the "result" output.
# Packages torch[cuda], numpy, psutil (installed by the worker with pip when missing)
# EsaSim rewrites these lines from the block's definition each time it is saved: change the definition, not them.
# ── end of EsaSim block header ────────────────────────────────────────

"""Virtual patient mind, on another worker: the session block (node "session") and this one run at the same time in
one run, on two workers, linked by a peer link (ctx.peer). This block says which machine and GPUs it has; the session
decides whether it wants its mind here, and if so which model, how and on which card; then this block runs it (the
Local model part) and streams the replies back. All along it sends its worker's memory to the call view (channel
patient, type worker_memory), so the call's memory details show every worker of the run."""
import os
import socket
import threading
import time


def _gpus():
    """Every NVIDIA card of this worker, from nvidia-smi (no CUDA context): index, name, used, total, busy."""
    import subprocess
    out = []
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=index,name,memory.used,memory.total,utilization.gpu",
                            "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10)
        for line in r.stdout.strip().splitlines():
            p = [x.strip() for x in line.split(",")]
            if len(p) >= 5:
                out.append({"index": int(p[0]), "name": p[1], "used_gb": round(float(p[2]) / 1024, 2),
                            "total_gb": round(float(p[3]) / 1024, 2), "util": float(p[4]) if p[4].replace(".", "").isdigit() else None})
    except Exception:
        pass
    return out


def _gpu_by_pid():
    import subprocess
    by = {}
    try:
        r = subprocess.run(["nvidia-smi", "--query-compute-apps=pid,used_memory,gpu_bus_id", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=10)
        for line in r.stdout.strip().splitlines():
            p = [x.strip() for x in line.split(",")]
            if len(p) >= 2 and p[0].isdigit():
                by[int(p[0])] = by.get(int(p[0]), 0) + float(p[1]) / 1024
    except Exception:
        pass
    return by


def report(ctx, state):
    """This worker's memory now, as the call view draws it."""
    host = socket.gethostname()
    d = {"type": "worker_memory", "kind": "memory", "host": host, "node": ctx.params.get("_node") or "mind",
         "title": "%s · %s" % (os.environ.get("ESASIM_WORKER_NAME") or host, state.get("role") or "waiting for the session"), "t": round(time.time(), 3), "gpus": []}
    by = _gpu_by_pid()
    pid = state.get("pid")
    for g in _gpus():
        if state.get("gpu") is None or g["index"] != state.get("gpu"):
            continue                                     # only the card this session uses here
        items = []
        if pid and g["index"] == state.get("gpu"):
            gb = by.get(pid) or state.get("gb")
            items.append({"name": "Patient's mind (%s)" % state.get("model"), "gb": round(gb, 2) if gb else None,
                          "note": "%s-bit" % state.get("bits", 16)})
            items.append({"name": "Other programs on this GPU", "gb": round(max(0.0, g["used_gb"] - (gb or 0)), 2), "note": ""})
        elif g["used_gb"] > 0.05:
            items.append({"name": "Other programs", "gb": g["used_gb"], "note": "not used by this session"})
        g["items"] = items
        g["mind"] = bool(pid and g["index"] == state.get("gpu"))
        d["gpus"].append(g)
    try:
        import psutil
        vm = psutil.virtual_memory()
        d["ram"] = {"used_gb": round((vm.total - vm.available) / 1e9, 2), "total_gb": round(vm.total / 1e9, 2)}
        ri = []
        if pid:
            try:
                rss = psutil.Process(pid).memory_info().rss / 1e9
                ri.append({"name": "Patient's mind (its process)", "gb": round(rss, 2), "note": ""})
            except Exception:
                rss = 0
        else:
            rss = 0
        me = psutil.Process().memory_info().rss / 1e9
        ri.append({"name": "This block (Python)", "gb": round(me, 2), "note": ""})
        ri.append({"name": "Other programs", "gb": round(max(0.0, d["ram"]["used_gb"] - rss - me), 2), "note": ""})
        d["ram_items"] = ri
    except Exception:
        pass
    return d


def start_reporting(ctx, state, every=2.0):
    def loop():
        while not state.get("stop"):
            try:
                ctx.telemetry("patient", report(ctx, state))
            except Exception:
                pass
            time.sleep(every)
    threading.Thread(target=loop, daemon=True, name="worker-memory").start()


def run(ctx):
    node = str(ctx.params.get("session_node") or "session")
    tok_env = ctx.params.get("hf_token_env")
    token = os.environ.get(tok_env) if tok_env else None
    if token:
        os.environ.setdefault("HF_TOKEN", token)
    state = {"role": "waiting for the session"}
    start_reporting(ctx, state)
    try:
        if not hasattr(ctx, "peer"):
            ctx.log("This EsaSim has no peer links (ctx.peer) yet: nothing to do here.")
            state["role"] = "not used (this EsaSim has no worker-to-worker links yet)"
            time.sleep(8)                                # long enough for the call view to show it
            return {"used": False, "why": "no peer links"}
        t = time.time()
        try:
            link = ctx.peer(node, timeout=240)
        except Exception as e:  # noqa: BLE001  (the session ended, or did not start: it did without this block)
            ctx.log("Patient's mind: no session to serve (%s)" % str(e)[:200])
            state["role"] = "not used (no session to serve)"
            time.sleep(4)
            return {"used": False, "why": str(e)[:200]}
        ctx.log("Patient's mind: linked to the session (%s, %s) in %.1f s" % (link.way, getattr(link, "where", ""), time.time() - t))
        state["role"] = "linked to the session"
        out = ctx.parts["mind"].serve(link, log=ctx.log, token=token, state=state)
        try:
            link.close()
        except Exception:
            pass
        if not out.get("used", True):
            time.sleep(4)
        ctx.write_json("result.json", out) if hasattr(ctx, "write_json") else None
        return out
    finally:
        state["role"] = "ended"
        try:
            ctx.telemetry("patient", report(ctx, state))
        except Exception:
            pass
        state["stop"] = True
        for p in {os.path.join(str(getattr(ctx, "folder", "") or os.getcwd()), "inbox.jsonl"), os.path.join(os.getcwd(), "inbox.jsonl")}:
            try:                                         # what the call sent (the conversation): never a result of the run
                if os.path.isfile(p):
                    try:
                        os.remove(p)
                    except OSError:
                        open(p, "w").close()
            except Exception:  # noqa: BLE001
                pass
