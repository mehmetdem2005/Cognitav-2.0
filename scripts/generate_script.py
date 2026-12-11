import os, requests

API = os.environ["DEEPSEEK_BASE_URL"]
KEY = os.environ["DEEPSEEK_API_KEY"]
TASK = os.environ.get("TASK_PROMPT", "Varsayılan sahneyi kur ve render al.")

system = (
    "Sen Blender Python (bpy) uzmanısın. Sadece geçerli Python kodu döndür. "
    "Render için: bpy.context.scene.render.filepath = '//output/render_01.png'; "
    "bpy.ops.render.render(write_still=True)"
)

r = requests.post(f"{API}/chat/completions", headers={
    "Authorization": f"Bearer {KEY}", "Content-Type": "application/json"
}, json={
    "model": "deepseek-v4-pro",
    "messages": [
        {"role": "system", "content": system},
        {"role": "user", "content": TASK},
    ],
    "temperature": 0.2,
}, timeout=120)
r.raise_for_status()
code = r.json()["choices"][0]["message"]["content"]
code = code.replace("```python", "").replace("```", "").strip()

with open("render.py", "w") as f:
    f.write(code)
print("Wrote render.py")
