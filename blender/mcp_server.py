"""Blender MCP server — batch-style tools for context efficiency."""
import asyncio, base64, json, os, subprocess, tempfile
from pathlib import Path
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import uvicorn

WORKSPACE = Path("/workspace")
WORKSPACE.mkdir(exist_ok=True)

app = FastAPI(title="Blender MCP")

class ScriptReq(BaseModel):
    code: str
    timeout: int = 120

def run_bpy(code: str, timeout: int = 120) -> dict:
    """Execute bpy code in headless Blender, return stdout/stderr/artifacts."""
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as f:
        f.write(code)
        script = f.name
    try:
        proc = subprocess.run(
            ["xvfb-run", "-a", "blender", "--background",
             "--python-exit-code", "1", "--python", script],
            capture_output=True, text=True, timeout=timeout,
            env={**os.environ, "DISPLAY": ":99"},
        )
        artifacts = [str(p) for p in (WORKSPACE / "output").glob("*")] if (WORKSPACE / "output").exists() else []
        return {
            "ok": proc.returncode == 0,
            "stdout": proc.stdout[-4000:],
            "stderr": proc.stderr[-4000:],
            "artifacts": artifacts,
        }
    finally:
        os.unlink(script)

@app.get("/health")
def health():
    return {"status": "ok"}

# ---- BATCH TOOLS (7 toplu araç) ----

@app.post("/tools/scene_ops")
def scene_ops(req: ScriptReq):
    """Sahne işlemleri: temizle, obje ekle, ışık/kamera kur, sahne bilgisi al."""
    return run_bpy(req.code, req.timeout)

@app.post("/tools/object_ops")
def object_ops(req: ScriptReq):
    """Obje işlemleri: transform, modifier, mesh düzenleme."""
    return run_bpy(req.code, req.timeout)

@app.post("/tools/material_ops")
def material_ops(req: ScriptReq):
    """Materyal: shader node grafiği, PBR parametreleri."""
    return run_bpy(req.code, req.timeout)

@app.post("/tools/render_ops")
def render_ops(req: ScriptReq):
    """Render: engine, çözünürlük, output path, tek kare veya animasyon."""
    return run_bpy(req.code, req.timeout)

@app.post("/tools/analysis_ops")
def analysis_ops(req: ScriptReq):
    """Analiz: sahne istatistikleri, obje envanteri, geometri raporları."""
    return run_bpy(req.code, req.timeout)

@app.post("/tools/file_ops")
def file_ops(req: ScriptReq):
    """Dosya: .blend kaydet/yükle, export (glb/obj/fbx)."""
    return run_bpy(req.code, req.timeout)

@app.post("/tools/batch")
def batch(req: ScriptReq):
    """Çoklu adım: tek Blender oturumunda sıralı çalıştırma."""
    return run_bpy(req.code, req.timeout)

@app.get("/tools/list")
def list_tools():
    """MCP keşfi için araç şeması."""
    return {"tools": [
        {"name": "scene_ops",    "description": "Sahne oluştur/temizle/sorgula"},
        {"name": "object_ops",   "description": "Obje ekle/dönüştür/modifiye et"},
        {"name": "material_ops", "description": "Materyal ve shader düzenle"},
        {"name": "render_ops",   "description": "Render al (PNG/EXR, tek kare veya animasyon)"},
        {"name": "analysis_ops", "description": "Sahne/geometri analiz raporları"},
        {"name": "file_ops",     "description": ".blend kaydet/yükle, glb/obj/fbx export"},
        {"name": "batch",        "description": "Çoklu adımı tek oturumda çalıştır"},
    ]}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("MCP_PORT", 9876)))
