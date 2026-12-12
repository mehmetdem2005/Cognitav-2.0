"""Offline tests of feedback transfer, task routing and report status."""
import os
from pathlib import Path
import sys
import subprocess
import tempfile
from unittest.mock import patch

repo = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(repo / "scripts"))
import generate_script
from task_mode import mode

assert mode("açık dünya için ağaç") == "asset"
assert mode("kahve fincanı") == "still"
assert mode("açık dünya için video") == "video"
with tempfile.TemporaryDirectory() as folder:
    os.chdir(folder)
    with patch.dict(os.environ, DEEPSEEK_API_KEY="offline", TASK_PROMPT="video",
                    ITERATION="2", PREV_SCRIPT="old_geometry", PREV_ERROR="UV_ERROR",
                    PREV_REPORT="improve_lighting"), patch("generate_script.requests.post") as post:
        post.return_value.json.return_value = {"choices": [{"message": {
            "content": "mesh = bmesh.new()\nbpy.ops.render.render(write_still=True)"}}]}
        generate_script.main()
        request = post.call_args.kwargs["json"]
        assert request["model"] == "deepseek-flash" and request["reasoning_effort"] == "max"
        assert all(x in request["messages"][1]["content"] for x in ("old_geometry", "UV_ERROR", "improve_lighting"))
        assert "import bmesh" in Path("render.py").read_text()
    args = ["bash", str(repo / "scripts/orchestrate.sh"), "summarize", ".", "output/summary.md"]
    Path("render_1_error.txt").write_text("UV_ERROR")
    subprocess.run(args, check=True)
    passed = Path("output/summary.passed")
    assert not passed.exists()
    Path("render_2.png").write_bytes(b"fixture")
    Path("vision_2.json").write_text('{"pass":true,"score":91}')
    subprocess.run(args, check=True)
    assert passed.read_text() == "2"
    assert "İterasyon 3" not in Path("output/summary.md").read_text()
