"""Download CC0 leaf cutout atlases from ambientCG before Blender runs."""
import io
import json
from pathlib import Path
import zipfile
import requests

OUT = Path("assets/foliage")
OUT.mkdir(parents=True, exist_ok=True)
# ambientCG publishes these Leaf Set atlases under CC0 1.0.
ASSETS = ("LeafSet005", "LeafSet014", "LeafSet006")
manifest = {"source": "ambientCG", "license": "CC0 1.0", "assets": []}
session = requests.Session()
session.headers["User-Agent"] = "Cognitav-2.0 foliage atlas fetcher"

for asset_id in ASSETS:
    filename = f"{asset_id}_2K-PNG.zip"
    response = session.get("https://ambientcg.com/get", params={"file": filename}, timeout=120)
    response.raise_for_status()
    if not response.content.startswith(b"PK"):
        raise RuntimeError(f"Unexpected download response for {asset_id}")
    extracted = []
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        for item in archive.infolist():
            if item.is_dir():
                continue
            name = Path(item.filename).name
            if Path(name).suffix.lower() not in {".png", ".tif", ".tiff"}:
                continue
            target = OUT / asset_id / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(item))
            extracted.append(str(target))
    if not extracted:
        raise RuntimeError(f"No PNG/TIFF maps found in {filename}")
    manifest["assets"].append({
        "id": asset_id,
        "url": f"https://ambientcg.com/a/{asset_id}",
        "download": filename,
        "files": extracted,
    })

(OUT / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
print(f"Fetched {len(manifest['assets'])} CC0 leaf atlases and {sum(len(a['files']) for a in manifest['assets'])} image maps.")
