"""Generate one Blender scene script from a natural-language task.

This file runs only in the API-enabled generation job. Its output is an
artifact; it is never executed in this job.
"""
import ast
import os
import re
from pathlib import Path

import requests


def api_base() -> str:
    base = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com").strip().rstrip("/")
    # Accept older secrets that include the OpenAI-compatible /v1 suffix.
    if base.endswith("/v1"):
        base = base[:-3]
    return base


def extract_code(text: str) -> str:
    text = text.strip()
    text = re.sub(r"^\s*```(?:python)?\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*```\s*$", "", text)
    return text.strip()


def main() -> None:
    key = os.environ["DEEPSEEK_API_KEY"]
    api = api_base()
    task = os.environ.get("TASK_PROMPT", "Boş sahneye kırmızı bir küp ekle ve render al.").strip()
    task = re.sub(r"^/render\s*", "", task, count=1).strip() or "Boş sahneye kırmızı bir küp ekle ve render al."

    iteration = int(os.environ.get("ITERATION", "1"))
    previous = os.environ.get("PREV_REPORT", "").strip()

    system = (
        "Sen Blender 4.2 Python (bpy) uzmanısın. Yalnızca çalıştırılabilir Python "
        "kodu döndür; Markdown veya açıklama ekleme. Dosya bpy ile çalıştırılacak. "
        "İlk import satırı 'import bpy' olmalı ve hemen ardından "
        "bpy.ops.wm.read_factory_settings(use_empty=True) çağrılmalı. "
        "Render çözünürlüğü görevde belirtileni kullanmalı; belirtilmemişse 512x512. "
        "Render motoru MUTLAKA CYCLES olmalı; GPU kullanma, CPU cihazını seç ve 64 sample ayarla. "
        "Kamerayı istenen nesneyi net görecek şekilde konuya yönelt; gerekli ışıkları ekle. "
        "PNG formatını ve çözünürlük yüzdesini 100 olarak ayarla. "
        "Çıktı yolu MUTLAKA 'output/render.png' olmalı ve betiğin son işlemi "
        "bpy.ops.render.render(write_still=True) olmalı. "
        "os, subprocess, socket, requests, urllib, pathlib gibi modülleri import etme; "
        "dosya veya ağ işlemi yapma. İş akışı render.py çalıştırılmadan önce output klasörünü oluşturur; "
        "bpy.path.ensure_dir çağırma. cap_ends parametresini hiçbir Blender operatörüne verme. " +
        "cycles preferences içindeki compute_device_type alanına CPU atama; CPU seçimi yalnızca scene.cycles.device = 'CPU' ile yapılır. ""Sadece Blender sahnesini oluştur ve render al."
    )

    user_message = f"Görev: {task}\nİterasyon: {iteration} / 3"
    if previous:
        user_message += (
            "\n\nÖnceki render'ın vision raporu (JSON):\n"
            + previous
            + "\nBu rapordaki sorunları dikkate alarak sahneyi iyileştir. "
              "Önceki başarılı özellikleri koru."
        )

    response = requests.post(
        f"{api}/chat/completions",
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        json={
            "model": os.environ.get("DEEPSEEK_CODE_MODEL", "deepseek-v4-pro"),
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user_message},
            ],
            "temperature": 0.2,
        },
        timeout=180,
    )
    response.raise_for_status()
    payload = response.json()
    content = payload["choices"][0]["message"]["content"]
    if not isinstance(content, str):
        raise TypeError("DeepSeek code response content was not text.")

    code = extract_code(content)
    if not code:
        raise ValueError("DeepSeek returned an empty Blender script.")

    # Enforce CPU Cycles immediately before the single final render call.
    # This is applied by our trusted wrapper, not left to the generated script.
    render_call = "bpy.ops.render.render(write_still=True)"
    if code.count(render_call) != 1:
        raise ValueError("Generated script must contain exactly one final render call.")

    required = (
        "import bpy",
        "bpy.ops.wm.read_factory_settings(use_empty=True)",
        "output/render.png",
        render_call,
    )
    missing = [item for item in required if item not in code]
    if missing:
        raise ValueError("Generated script is missing required Blender statements: " + ", ".join(missing))

    cycles_setup = (
        "bpy.context.scene.render.engine = 'CYCLES'\n"
        "bpy.context.scene.cycles.samples = 64\n"
        "bpy.context.scene.cycles.device = 'CPU'\n"
        "bpy.context.scene.render.image_settings.file_format = 'PNG'\n"
        "bpy.context.scene.render.resolution_percentage = 100\n"
    )
    code = code.replace(render_call, cycles_setup + render_call, 1)

    # Remove Blender API mistakes that are known to crash headless Cycles.
    # Blender creates the output folder in the render workflow; bpy.path.ensure_dir
    # is not a Blender 4.2 API. CPU is selected on scene.cycles.device, not on
    # the hardware preference enum.
    code = re.sub(
        r"""(?m)^\s*.*compute_device_type\s*=\s*['"]CPU['"].*\n?""",
        "# removed unsupported CPU device preference assignment\n",
        code,
    )
    code = re.sub(
        r"(?m)^\s*bpy\.path\.ensure_dir\([^\n]*\)\s*$",
        "# output directory is pre-created by the render workflow",
        code,
    )

    # Blender 4.2's primitive_cylinder_add does not accept cap_ends.
    # Strip that hallucinated keyword before AST validation and Blender execution.
    code = re.sub(r",\s*cap_ends\s*=\s*(?:True|False)", "", code)
    code = re.sub(r"\bcap_ends\s*=\s*(?:True|False)\s*,\s*", "", code)

    # Static validation only. The generated program is executed later in a
    # separate, API-key-free GitHub Actions job.
    ast.parse(code, filename="render.py")
    Path("render.py").write_text(code + "\n", encoding="utf-8")
    print(f"Generated render.py for iteration {iteration} ({len(code)} chars).")


if __name__ == "__main__":
    main()
