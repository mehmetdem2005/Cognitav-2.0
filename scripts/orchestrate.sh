#!/usr/bin/env bash
# Stage runner used by separate GitHub Actions jobs.
# API-enabled jobs call "generate" or "vision". The "render" stage is run
# in a different job with no DeepSeek secrets or write permissions.
set -euo pipefail

stage="${1:-}"
iteration="${2:-1}"
mkdir -p output

case "$stage" in
  generate)
    : "${DEEPSEEK_API_KEY:?DEEPSEEK_API_KEY secret is required in generate job}"
    : "${DEEPSEEK_BASE_URL:?DEEPSEEK_BASE_URL secret is required in generate job}"
    export ITERATION="$iteration"
    python3 scripts/generate_script.py
    python3 scripts/safe_check.py render.py
    ;;

  render)
    if [[ ! -f render.py ]]; then
      echo "ERROR: render.py artifact is missing." >&2
      exit 1
    fi
    python3 scripts/safe_check.py render.py
    log="output/blender_${iteration}.log"
    if ! env -u DEEPSEEK_API_KEY -u DEEPSEEK_BASE_URL \
      xvfb-run -a blender --background --python render.py >"$log" 2>&1; then
      echo "ERROR: Blender failed in iteration $iteration." >&2
      tail -n 60 "$log" >&2 || true
      exit 1
    fi
    if [[ ! -s output/render.png ]]; then
      echo "ERROR: output/render.png was not created." >&2
      tail -n 60 "$log" >&2 || true
      exit 1
    fi
    mv output/render.png "output/render_${iteration}.png"
    echo "Render completed: output/render_${iteration}.png"
    ;;

  vision)
    : "${DEEPSEEK_API_KEY:?DEEPSEEK_API_KEY secret is required in vision job}"
    : "${DEEPSEEK_BASE_URL:?DEEPSEEK_BASE_URL secret is required in vision job}"
    image="output/render_${iteration}.png"
    python3 scripts/vision_feedback.py "$image" > "output/vision_${iteration}.json"
    python3 - "$iteration" <<'PY'
import json
import sys
from pathlib import Path

iteration = sys.argv[1]
report = json.loads(Path(f"output/vision_{iteration}.json").read_text(encoding="utf-8"))
print(f"Iteration {iteration}: pass={report['pass']}, score={report['score']}")
print("Issues:", "; ".join(report["issues"]) or "none")
PY
    ;;

  summarize)
    source_dir="${2:-collected}"
    destination="${3:-output/summary.md}"
    python3 - "$source_dir" "$destination" <<'PY'
import json
import sys
from pathlib import Path

root = Path(sys.argv[1])
destination = Path(sys.argv[2])
lines = ["## Blender AI Loop — sonuç özeti", ""]
any_render = False
passed_at = None

for i in range(1, 4):
    report_path = next(root.glob(f"**/vision_{i}.json"), None) if root.exists() else None
    render_path = next(root.glob(f"**/render_{i}.png"), None) if root.exists() else None

    lines.append(f"### İterasyon {i}")
    if render_path:
        any_render = True
        lines.append(f"- Render: `{render_path.name}`")
    else:
        lines.append("- Render: üretilmedi (işlem başarısız veya bu iterasyon atlandı).")

    if report_path:
        try:
            report = json.loads(report_path.read_text(encoding="utf-8"))
            lines.append(f"- Skor: **{report.get('score', 0)}/100**")
            lines.append(f"- PASS: **{bool(report.get('pass', False))}**")
            issues = report.get("issues", [])
            lines.append("- Sorunlar: " + ("; ".join(map(str, issues)) if issues else "Yok"))
            if report.get("pass") and passed_at is None:
                passed_at = i
        except Exception as exc:
            lines.append(f"- Vision raporu okunamadı: {exc}")
    else:
        lines.append("- Vision: rapor yok (iterasyon tamamlanmadı).")
    lines.append("")

if passed_at is not None:
    lines.append(f"✅ **PASSED — iterasyon {passed_at}**")
elif any_render:
    lines.append("⚠️ Üç iterasyonda PASS alınamadı veya vision aşaması tamamlanamadı.")
else:
    lines.append("❌ Render üretilemedi. Actions iş adımlarının loglarını kontrol et.")

destination.parent.mkdir(parents=True, exist_ok=True)
destination.write_text("\n".join(lines) + "\n", encoding="utf-8")
print(destination.read_text(encoding="utf-8"))
PY
    ;;

  *)
    echo "Usage: $0 {generate|render|vision|summarize} [iteration] [path]" >&2
    exit 2
    ;;
esac
