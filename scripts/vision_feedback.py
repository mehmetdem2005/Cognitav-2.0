"""Analyze a Blender render and emit a normalized JSON report."""
import base64
import json
import os
import re
import sys
from pathlib import Path

import requests
from task_mode import mode


def api_base() -> str:
    base = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com").strip().rstrip("/")
    return base


def parse_json(text: str) -> dict:
    text = text.strip()
    text = re.sub(r"^\s*```(?:json)?\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*```\s*$", "", text)
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, flags=re.DOTALL)
        if not match:
            raise
        data = json.loads(match.group(0))

    if not isinstance(data, dict):
        raise ValueError("Vision response must be a JSON object.")

    passed = data.get("pass", False)
    if not isinstance(passed, bool):
        passed = False
    try:
        score = max(0, min(100, int(data.get("score", 0))))
    except (TypeError, ValueError):
        score = 0

    issues = data.get("issues", [])
    suggestions = data.get("suggestedOperations", [])
    if not isinstance(issues, list):
        issues = [str(issues)]
    if not isinstance(suggestions, list):
        suggestions = [str(suggestions)]

    return {
        "pass": passed,
        "score": score,
        "issues": [str(item) for item in issues[:20]],
        "suggestedOperations": [str(item) for item in suggestions[:20]],
    }


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("Usage: vision_feedback.py <render.png>")

    image_path = Path(sys.argv[1])
    if not image_path.is_file():
        raise FileNotFoundError(f"Render image not found: {image_path}")

    key = os.environ["DEEPSEEK_API_KEY"]
    image_data = base64.b64encode(image_path.read_bytes()).decode("ascii")
    prompt = (
        "Inspect the Blender render against the exact user request. Return JSON only with schema "
        '{"pass": true or false, "score": 0-100, "issues": [string], '
        '"suggestedOperations": [string]}. '
        "Be strict: pass=true only when the requested object is present, visually convincing, "
        "and the requested style is followed. If the user asks for realistic/natural appearance "
        "or explicitly rejects stylization, cartoon, toy-like, illustration, and stylized low-poly "
        "appearance are failures, not acceptable interpretations. "
        "Do not reward a merely recognizable primitive model. Assess silhouette, anatomy, materials, "
        "lighting, detail, and overall production quality. Put actionable, concrete corrections "
        "in suggestedOperations so the next generator iteration can implement them. "
        "You only receive a rendered PNG. Do NOT claim that UVs, GLB export, baked files, or texture-node wiring are absent or incorrect; those cannot be inspected from this image and are checked by a separate technical validator. "
        "Judge only what is actually visible: tree silhouette, natural botanical structure, trunk and branch shapes, visible roots, foliage density and variation, realism, material appearance, lighting, and whether the result is clearly non-stylized when requested. "
        "Flat-looking bark or leaves may be criticized as a visible appearance issue, but do not assert that a bake file or map is missing based on the render."
    )
    task = os.environ.get("TASK_PROMPT", "").strip()
    task = re.sub(r"^/render\s*", "", task, count=1).strip()
    if mode(task) == "video":
        prompt += " The PNG shows six chronological frames in two rows. Check pose changes, framing, continuity and visible action. Do not infer smooth playback from stills."
    if task:
        prompt += "\nExact user task and style constraints: " + task

    response = requests.post(
        f"{api_base()}/chat/completions",
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        json={
            "model": os.environ.get("DEEPSEEK_VISION_MODEL", "deepseek-flash"),
            "max_tokens": 800,
            "messages": [{
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {
                        "url": f"data:image/png;base64,{image_data}"
                    }},
                ],
            }],
            "temperature": 0.1,
            "thinking": {"type": "enabled"},
            "reasoning_effort": "low",
            "response_format": {"type": "json_object"},
        },
        timeout=180,
    )
    response.raise_for_status()
    result = response.json()["choices"][0]["message"]["content"]
    report = parse_json(result if isinstance(result, str) else json.dumps(result))
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
