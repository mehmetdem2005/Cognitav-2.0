"""Offline generation stub and real Cycles/ffmpeg integration test."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

repo = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(repo / "scripts"))
import generate_script

scene = """
import bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add()
bpy.context.scene.cycles.use_denoising = False
cube = bpy.context.object
cube.location.x = -1
cube.keyframe_insert(data_path="location", frame=1)
cube.location.x = 1
cube.keyframe_insert(data_path="location", frame=48)
bpy.ops.object.camera_add(location=(0,0,10))
bpy.context.scene.camera = bpy.context.object
bpy.ops.object.light_add(type='AREA', location=(0,0,4))
bpy.context.object.data.energy = 500
bpy.ops.render.render(write_still=True)
"""

with tempfile.TemporaryDirectory() as folder:
    os.chdir(folder)
    Path("scripts").symlink_to(repo / "scripts")
    os.environ["TASK_PROMPT"] = "Küp animasyonu video"
    with patch.dict(os.environ, DEEPSEEK_API_KEY="offline"), patch("generate_script.requests.post") as post:
        post.return_value.json.return_value = {"choices": [{"message": {"content": scene}}]}
        generate_script.main()
    args = ["bash", "scripts/orchestrate.sh", "render", "1"]
    subprocess.run(args, check=True)
    assert Path("output/video_1.mp4").stat().st_size > 0
    Path("render.py").write_text("raise ValueError('TEST_FAILURE')")
    assert subprocess.run(args, capture_output=True).returncode != 0
    assert "TEST_FAILURE" in Path("output/render_1_error.txt").read_text()
