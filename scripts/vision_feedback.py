import base64, json, os, sys, requests

API = os.environ["DEEPSEEK_BASE_URL"]
KEY = os.environ["DEEPSEEK_API_KEY"]
IMG = sys.argv[1] if len(sys.argv) > 1 else "output/render_01.png"

b64 = base64.b64encode(open(IMG, "rb").read()).decode()

r = requests.post(f"{API}/chat/completions", headers={
    "Authorization": f"Bearer {KEY}", "Content-Type": "application/json"
}, json={
    "model": "deepseek-v4-flash-vision-exp",
    "messages": [{
        "role": "user",
        "content": [
            {"type": "text", "text": (
                "Bu Blender render'ını değerlendir. Sadece JSON döndür: "
                '{"pass": bool, "score": 0-100, "issues": [string], "suggestedOperations": [string]}'
            )},
            {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}},
        ],
    }],
    "temperature": 0.1,
}, timeout=120)
r.raise_for_status()
print(r.json()["choices"][0]["message"]["content"])
