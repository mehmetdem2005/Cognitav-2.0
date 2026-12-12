#!/usr/bin/env bash
# Stage runner used by separate GitHub Actions jobs.
# API-enabled jobs call "generate" or "vision". The render stage has no API secrets.
set -euo pipefail

stage="${1:-}"
iteration="${2:-1}"
mkdir -p output

case "$stage" in
  generate)
    : "${DEEPSEEK_API_KEY:?DEEPSEEK_API_KEY secret is required in generate job}"
    export DEEPSEEK_BASE_URL="${DEEPSEEK_BASE_URL:-https://api.deepseek.com}"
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
    prompt_lower="${TASK_PROMPT:-}"
    prompt_lower="${prompt_lower,,}"
    if [[ "$prompt_lower" == "[ada-fethi]"* ]]; then
      python3 -c 'import sys; sys.path.insert(0,"scripts"); import actor; actor.describe()'
    fi
    mode=$(python3 scripts/task_mode.py "$prompt_lower")
    if [[ "$prompt_lower" =~ ağaç|tree|foliage|yaprak ]]; then
      echo "Fetching CC0 foliage atlases from ambientCG..."
      python3 scripts/fetch_foliage_atlas.py
    fi
    log="output/blender_${iteration}.log"
    error_path="output/render_${iteration}_error.txt"
    rm -f output/render.png "$error_path"
    extra=()
    if [[ "$mode" == video ]]; then
      mkdir -p frames
      rm -f frames/frame_*.png
      extra=(--python scripts/movie.py)
    fi
    if ! env -u DEEPSEEK_API_KEY -u DEEPSEEK_BASE_URL \
      timeout 30m blender --background --python-exit-code 1 --python render.py "${extra[@]}" >"$log" 2>&1; then
      {
        echo "BLENDER_EXECUTION_ERROR: iteration $iteration"
        tail -n 60 "$log" || true
      } > "$error_path"
      cat "$error_path" >&2
      exit 1
    fi
    if [[ "$mode" == video ]]; then
      if ! python3 scripts/movie.py "$iteration" >>"$log" 2>&1; then
        tail -n 25 "$log" > "$error_path"
        cat "$error_path" >&2
        exit 1
      fi
    fi
    if [[ ! -s output/render.png ]]; then
      {
        echo "RENDER_OUTPUT_MISSING: output/render.png was not created in iteration $iteration"
        tail -n 60 "$log" || true
      } > "$error_path"
      cat "$error_path" >&2
      exit 1
    fi
    mv output/render.png "output/render_${iteration}.png"

    image_path="output/render_${iteration}.png"
    error_path="output/render_${iteration}_error.txt"
    if ! python3 - "$image_path" "$error_path" <<'PY'
import sys
from pathlib import Path

image_path = Path(sys.argv[1])
error_path = Path(sys.argv[2])
try:
    from PIL import Image, ImageStat
    with Image.open(image_path) as image:
        grayscale = image.convert("L")
        mean_brightness = ImageStat.Stat(grayscale).mean[0]
        print(f"Average brightness: {mean_brightness:.1f}/255")
        if mean_brightness < 5:
            message = f"BLACK_IMAGE: mean brightness {mean_brightness:.1f}/255 (minimum allowed: 5.0)"
            error_path.write_text(message + "\n", encoding="utf-8")
            print(message, file=sys.stderr)
            raise SystemExit(1)
    error_path.unlink(missing_ok=True)
except SystemExit:
    raise
except Exception as exc:
    message = f"IMAGE_VALIDATION_ERROR: {type(exc).__name__}: {exc}"
    error_path.write_text(message + "\n", encoding="utf-8")
    print(message, file=sys.stderr)
    raise SystemExit(2)
PY
    then
      echo "ERROR: render ${iteration} was rejected by image validation." >&2
      cat "$error_path" >&2 || true
      exit 1
    fi

    if [[ "$mode" == asset ]]; then
      echo "Validating UV-mapped GLB and baked PBR texture deliverables..."
      validation_log="output/game_asset_validation_${iteration}.log"
      if ! python3 - <<'PY' > "$validation_log" 2>&1
import json
import struct
from pathlib import Path
from PIL import Image

root = Path("output")
required = ["game_asset.glb", "basecolor.png", "normal.png", "roughness.png", "ao.png"]
missing = [name for name in required if not (root / name).is_file() or (root / name).stat().st_size == 0]
if missing:
    raise SystemExit("Missing game-ready deliverables: " + ", ".join(missing))

glb = (root / "game_asset.glb").read_bytes()
if len(glb) < 20 or glb[:4] != b"glTF":
    raise SystemExit("game_asset.glb is not a valid GLB container.")
version, total_length = struct.unpack_from("<II", glb, 4)
if version != 2 or total_length != len(glb):
    raise SystemExit("GLB header/version/length validation failed.")
json_length, json_type = struct.unpack_from("<II", glb, 12)
if json_type != 0x4E4F534A:
    raise SystemExit("GLB JSON chunk is missing.")
doc = json.loads(glb[20:20 + json_length].decode("utf-8").rstrip(" \t\r\n\0"))
meshes = doc.get("meshes", [])
if len(meshes) != 1:
    raise SystemExit(f"Tree asset must be one combined mesh; GLB contains {len(meshes)} mesh objects.")
materials = doc.get("materials", [])
textures = doc.get("textures", [])
images = doc.get("images", [])
if not materials or len(textures) < 4 or len(images) < 4:
    raise SystemExit(f"GLB must embed all four PBR maps and materials; found {len(materials)} materials, {len(textures)} textures, {len(images)} images.")
if any("bufferView" not in image for image in images):
    raise SystemExit("All GLB textures must be embedded in the GLB binary, not external URI files.")
has_uv = any("TEXCOORD_0" in primitive.get("attributes", {}) for mesh in meshes for primitive in mesh.get("primitives", []))
if not has_uv:
    raise SystemExit("GLB mesh has no TEXCOORD_0 UV channel.")
for material in materials:
    pbr = material.get("pbrMetallicRoughness", {})
    if not pbr.get("baseColorTexture") or not pbr.get("metallicRoughnessTexture") or not material.get("normalTexture") or not material.get("occlusionTexture"):
        raise SystemExit(f"Material {material.get('name', '<unnamed>')} must wire base color, normal, roughness and AO textures.")
for name in required[1:]:
    with Image.open(root / name) as image:
        image.verify()
    with Image.open(root / name) as image:
        if image.width < 2048 or image.height < 2048:
            raise SystemExit(f"{name} must be at least 2048x2048; got {image.size}.")
print("GLB mesh, UVs, PBR materials, embedded textures and four baked PNG maps validated.")
PY
      then
        {
          echo "GAME_ASSET_VALIDATION_FAILED: GLB/UV/baked PBR map checks did not pass."
          cat "$validation_log"
        } > "$error_path"
        cat "$error_path" >&2
        exit 1
      fi
    fi
    echo "Render completed and required output validation passed: $image_path"
    ;;

  vision)
    : "${DEEPSEEK_API_KEY:?DEEPSEEK_API_KEY secret is required in vision job}"
    export DEEPSEEK_BASE_URL="${DEEPSEEK_BASE_URL:-https://api.deepseek.com}"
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

for i in range(1, 7):
    report_path = next(root.glob(f"**/vision_{i}.json"), None) if root.exists() else None
    render_path = next(root.glob(f"**/render_{i}.png"), None) if root.exists() else None

    error_path = next(root.glob(f"**/render_{i}_error.txt"), None) if root.exists() else None
    generate_error_path = next(root.glob(f"**/generate_{i}_error.txt"), None) if root.exists() else None
    if not any((generate_error_path, error_path, report_path, render_path)):
        continue
    lines.append(f"### İterasyon {i}")
    if next(root.glob(f"**/video_{i}.mp4"), None):
        lines.append(f"- Video: `video_{i}.mp4`")
    if generate_error_path:
        detail = generate_error_path.read_text(encoding="utf-8").strip()
        lines.append("- Script üretimi: **başarısız**")
        lines.append(f"- Üretim hatası: **{detail[-2500:]}**")
    else:
        lines.append("- Script üretimi: tamamlandı veya hata kaydı yok.")

    if render_path:
        any_render = True
        lines.append(f"- Render: `{render_path.name}`")
    elif error_path:
        detail = error_path.read_text(encoding="utf-8").strip()
        lines.append("- Render/asset doğrulama: **başarısız**")
        lines.append(f"- Hata: **{detail[-2500:]}**")
    else:
        lines.append("- Render: üretilmedi (işlem başarısız veya bu iterasyon atlandı).")

    if report_path:
        try:
            report = json.loads(report_path.read_text(encoding="utf-8"))
            lines.append(f"- Skor: **{report.get('score', 0)}/100**")
            lines.append(f"- PASS: **{bool(report.get('pass', False))}**")
            issues = report.get("issues", [])
            lines.append("- Sorunlar: " + ("; ".join(map(str, issues)) if issues else "Yok"))
            if render_path and report.get("pass") is True and passed_at is None:
                passed_at = i
        except Exception as exc:
            lines.append(f"- Vision raporu okunamadı: {exc}")
    else:
        lines.append("- Vision: rapor yok (render/analiz tamamlanmadı veya iterasyon atlandı).")
    lines.append("")

if passed_at is not None:
    lines.append(f"✅ **PASSED — iterasyon {passed_at}; sonraki iterasyonlar otomatik atlandı.**")
elif any_render:
    lines.append("⚠️ **6 iterasyona kadar çalışıldı; PASS alınamadı veya bir aşama tamamlanamadı.**")
else:
    lines.append("❌ Render üretilemedi. Actions iş adımlarının loglarını kontrol et.")

destination.parent.mkdir(parents=True, exist_ok=True)
destination.with_suffix(".passed").unlink(missing_ok=True)
if passed_at:
    destination.with_suffix(".passed").write_text(str(passed_at))
destination.write_text("\n".join(lines) + "\n", encoding="utf-8")
print(destination.read_text(encoding="utf-8"))
PY
    ;;

  *)
    echo "Usage: $0 {generate|render|vision|summarize} [iteration] [path]" >&2
    exit 2
    ;;
esac
