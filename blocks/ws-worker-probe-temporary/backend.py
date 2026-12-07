# ── EsaSim block ──────────────────────────────────────────────────────
# Worker probe (temporary) (ws-worker-probe-temporary) · version 1 · worker block, Python: def run(ctx)
# Lists what a block can learn about its worker: environment variables, the ctx fields, the worker's folders
# Workspace: Gianluca De Novi's workspace · Author: Gianluca De Novi
# Saved: 2026-12-07
#
# Inputs   ctx.inputs["id"] is a list of files: .path .name .size .read_text() .read_json()
#   (none)
# Outputs  ctx.output("id", "name.ext") is the path to write; ctx.write_json / ctx.write_text
#   telemetry   Live telemetry            ctx.telemetry("channel", data) while it runs
# Settings ctx.params["key"]
#   (none)
# Runs on  Any worker. Return a dict to fill the "result" output.
# EsaSim rewrites these lines from the block's definition each time it is saved: change the definition, not them.
# ── end of EsaSim block header ────────────────────────────────────────

import json
import os


def run(ctx):
    env = {k: (v if len(v) < 200 else v[:200]) for k, v in os.environ.items()
           if any(s in k.upper() for s in ("ESASIM", "WORKER", "MACHINE", "NODE", "TASK", "JOB"))
           and not any(s in k.upper() for s in ("TOKEN", "SECRET", "KEY", "PASS"))}
    ctx.log("ENV " + json.dumps(env, sort_keys=True))
    ctx.log("CTX " + ", ".join(sorted(a for a in dir(ctx) if not a.startswith("__"))))
    for a in ("task", "worker", "machine", "job", "run", "folder"):
        try:
            v = getattr(ctx, a)
            ctx.log("ctx.%s = %r" % (a, v if not hasattr(v, "__dict__") else vars(v)))
        except Exception as e:  # noqa: BLE001
            ctx.log("ctx.%s: %s" % (a, e))
    here = os.path.abspath(os.getcwd())
    for up in range(1, 5):
        d = here
        for _ in range(up):
            d = os.path.dirname(d)
        try:
            names = sorted(os.listdir(d))[:60]
        except Exception as e:  # noqa: BLE001
            names = [str(e)]
        ctx.log("DIR %s: %s" % (d, ", ".join(names)))
    for d in [os.path.dirname(os.path.dirname(os.path.dirname(here))), os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(here))))]:
        for fn in ("config.json", "worker.json", "settings.json", "esasim.json", "worker.ini", "config.ini"):
            p = os.path.join(d, fn)
            if os.path.isfile(p):
                txt = open(p, encoding="utf-8", errors="replace").read()
                try:
                    j = json.loads(txt)
                    j = {k: v for k, v in j.items() if not any(s in k.lower() for s in ("token", "secret", "key", "pass"))}
                    txt = json.dumps(j)[:1500]
                except Exception:  # noqa: BLE001
                    txt = "\n".join(l for l in txt.splitlines() if not any(s in l.lower() for s in ("token", "secret", "key", "pass")))[:1500]
                ctx.log("FILE %s: %s" % (p, txt))
    return {"ok": True}
