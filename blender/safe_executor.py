"""Single-process Blender step runner with on-disk checkpoints.

Invoked by mcp_server.py as:
  blender --background --python /app/safe_executor.py -- steps.json result.json

Each successful step is checkpointed AFTER execution. If a step fails, the
last known-good .blend file is reopened and later steps are not run.
"""
import bpy
import json
import os
import re
import sys
import traceback


def _save_checkpoint(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=path, copy=True)


def execute(steps, checkpoint_dir="/workspace/checkpoints"):
    os.makedirs(checkpoint_dir, exist_ok=True)
    results = []
    last_good = None
    initial_path = os.path.join(checkpoint_dir, "initial.blend")

    try:
        _save_checkpoint(initial_path)
        last_good = initial_path
    except Exception:
        return {
            "ok": False,
            "completed": 0,
            "total": len(steps),
            "results": [{
                "step": -1,
                "tool": "initial_checkpoint",
                "ok": False,
                "phase": "checkpoint",
                "error": traceback.format_exc(),
            }],
            "rolled_back_to": None,
        }

    for i, step in enumerate(steps):
        tool = str(step.get("tool_name") or f"step_{i}")
        code = step.get("code", "")
        safe_tool = re.sub(r"[^A-Za-z0-9_.-]+", "_", tool)[:64] or f"step_{i}"

        try:
            # Use a fresh namespace per step; Blender state remains in this process.
            namespace = {"bpy": bpy}
            exec(compile(code, f"<step_{i}_{safe_tool}>", "exec"), namespace, namespace)
        except Exception:
            entry = {
                "step": i,
                "tool": tool,
                "ok": False,
                "phase": "exec",
                "error": traceback.format_exc(),
            }
            try:
                bpy.ops.wm.open_mainfile(filepath=last_good)
                entry["rolled_back_to"] = last_good
            except Exception:
                entry["rollback_error"] = traceback.format_exc()
            results.append(entry)
            break

        # The checkpoint represents the state AFTER this step succeeded.
        cp_path = os.path.join(checkpoint_dir, f"step_{i:03d}_{safe_tool}.blend")
        try:
            _save_checkpoint(cp_path)
            last_good = cp_path
            results.append({
                "step": i,
                "tool": tool,
                "ok": True,
                "checkpoint": cp_path,
            })
        except Exception:
            entry = {
                "step": i,
                "tool": tool,
                "ok": False,
                "phase": "checkpoint",
                "error": traceback.format_exc(),
            }
            try:
                bpy.ops.wm.open_mainfile(filepath=last_good)
                entry["rolled_back_to"] = last_good
            except Exception:
                entry["rollback_error"] = traceback.format_exc()
            results.append(entry)
            break

    completed = sum(1 for item in results if item.get("ok"))
    failed = any(not item.get("ok") for item in results)
    return {
        "ok": not failed and completed == len(steps),
        "completed": completed,
        "total": len(steps),
        "results": results,
        "rolled_back_to": next(
            (item["rolled_back_to"] for item in reversed(results)
             if item.get("rolled_back_to")),
            None,
        ),
    }


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    if len(argv) != 2:
        raise SystemExit("Usage: safe_executor.py <steps.json> <result.json>")
    steps_file, out_file = argv
    try:
        with open(steps_file, encoding="utf-8") as handle:
            steps = json.load(handle)
        if not isinstance(steps, list):
            raise ValueError("steps must be a JSON array")
        result = execute(steps)
    except Exception:
        result = {"ok": False, "completed": 0, "total": 0, "results": [],
                  "fatal": traceback.format_exc()}
    with open(out_file, "w", encoding="utf-8") as handle:
        json.dump(result, handle)
