"""Blender execution REST service."""
import json
import os
import subprocess
import tempfile
from pathlib import Path

from fastapi import FastAPI
from pydantic import BaseModel, Field
import uvicorn

WORKSPACE = Path("/workspace")
WORKSPACE.mkdir(exist_ok=True)
SAFE_EXECUTOR = Path("/app/safe_executor.py")

app = FastAPI(title="Blender MCP")


class ScriptReq(BaseModel):
    code: str
    timeout: int = 120


class StepsReq(BaseModel):
    steps: list[dict] = Field(min_length=1)
    timeout: int = 300


def _run_blender(script_args, timeout):
    return subprocess.run(
        ["xvfb-run", "-a", "blender", "--background",
         "--python-exit-code", "1", *script_args],
        capture_output=True,
        text=True,
        timeout=timeout,
        env={**os.environ, "DISPLAY": ":99"},
    )


def run_bpy(code: str, timeout: int = 120) -> dict:
    """Run one script in its own Blender process."""
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as handle:
        handle.write(code)
        script = handle.name
    try:
        proc = _run_blender(["--python", script], timeout)
        artifacts = [str(p) for p in (WORKSPACE / "output").glob("*")] if (WORKSPACE / "output").exists() else []
        return {
            "ok": proc.returncode == 0,
            "returncode": proc.returncode,
            "stdout": proc.stdout[-4000:],
            "stderr": proc.stderr[-4000:],
            "artifacts": artifacts,
        }
    finally:
        if os.path.exists(script):
            os.unlink(script)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/tools/scene_ops")
def scene_ops(req: ScriptReq):
    return run_bpy(req.code, req.timeout)


@app.post("/tools/object_ops")
def object_ops(req: ScriptReq):
    return run_bpy(req.code, req.timeout)


@app.post("/tools/material_ops")
def material_ops(req: ScriptReq):
    return run_bpy(req.code, req.timeout)


@app.post("/tools/render_ops")
def render_ops(req: ScriptReq):
    return run_bpy(req.code, req.timeout)


@app.post("/tools/analysis_ops")
def analysis_ops(req: ScriptReq):
    return run_bpy(req.code, req.timeout)


@app.post("/tools/file_ops")
def file_ops(req: ScriptReq):
    return run_bpy(req.code, req.timeout)


@app.post("/tools/batch")
def batch(req: ScriptReq):
    return run_bpy(req.code, req.timeout)


@app.post("/tools/execute_safe")
def execute_safe(req: StepsReq):
    """Run all steps in ONE Blender process with post-success checkpoints."""
    for index, step in enumerate(req.steps):
        if not isinstance(step, dict):
            return {"ok": False, "completed": 0, "total": len(req.steps),
                    "results": [{"step": index, "ok": False,
                                 "phase": "validation", "error": "step must be an object"}]}
        if not isinstance(step.get("code"), str) or not step["code"].strip():
            return {"ok": False, "completed": 0, "total": len(req.steps),
                    "results": [{"step": index, "tool": step.get("tool_name"),
                                 "ok": False, "phase": "validation", "error": "code must be a non-empty string"}]}

    steps_file = None
    out_file = None
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".steps.json", delete=False, encoding="utf-8") as handle:
            json.dump(req.steps, handle)
            steps_file = handle.name
        out_file = steps_file + ".out.json"

        proc = _run_blender(
            ["--python", str(SAFE_EXECUTOR), "--", steps_file, out_file],
            max(1, min(req.timeout, 1800)),
        )
        if os.path.exists(out_file):
            with open(out_file, encoding="utf-8") as handle:
                result = json.load(handle)
        else:
            result = {
                "ok": False,
                "completed": 0,
                "total": len(req.steps),
                "results": [],
                "error": "executor produced no result file",
                "stderr": proc.stderr[-2000:],
            }
        result["returncode"] = proc.returncode
        if proc.returncode != 0:
            result.setdefault("stderr", proc.stderr[-2000:])
        return result
    except subprocess.TimeoutExpired as exc:
        return {
            "ok": False,
            "completed": 0,
            "total": len(req.steps),
            "results": [],
            "error": f"Blender execution timed out after {exc.timeout} seconds",
        }
    except Exception as exc:
        return {
            "ok": False,
            "completed": 0,
            "total": len(req.steps),
            "results": [],
            "error": str(exc),
        }
    finally:
        for path in (steps_file, out_file):
            if path and os.path.exists(path):
                os.unlink(path)


@app.get("/tools/list")
def list_tools():
    return {"tools": [
        {"name": "scene_ops", "description": "Sahne oluştur/temizle/sorgula"},
        {"name": "object_ops", "description": "Obje ekle/dönüştür/modifiye et"},
        {"name": "material_ops", "description": "Materyal ve shader düzenle"},
        {"name": "render_ops", "description": "Render al (PNG/EXR, tek kare veya animasyon)"},
        {"name": "analysis_ops", "description": "Sahne/geometri analiz raporları"},
        {"name": "file_ops", "description": ".blend kaydet/yükle, glb/obj/fbx export"},
        {"name": "batch", "description": "Tek bir Python scriptini Blender'da çalıştır"},
        {"name": "execute_safe", "description": "Çoklu adımı tek Blender sürecinde checkpoint/rollback ile çalıştır"},
    ]}


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("MCP_PORT", 9876)))
