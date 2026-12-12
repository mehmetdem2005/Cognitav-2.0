"""Generate one Blender scene script from a natural-language task.

This file runs only in the API-enabled generation job. Its output is an
artifact; it is never executed in this job.
"""
import ast
import json
import os
import re
from pathlib import Path

import requests
from task_mode import mode
import actor


def api_base() -> str:
    base = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com").strip().rstrip("/")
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

    use_actor = task.casefold().startswith("[ada-fethi]")
    bones = actor.describe() if use_actor else []
    iteration = int(os.environ.get("ITERATION", "1"))
    previous_report = os.environ.get("PREV_REPORT", "").strip()[-3500:]
    previous_error = os.environ.get("PREV_ERROR", "").strip()[-4500:]
    previous_script = os.environ.get("PREV_SCRIPT", "").strip()[-30000:]

    system = """Sen Blender 4.2.0 Python (bpy) uzmanısın. SADECE geçerli Python kodu döndür; Markdown/açıklama YOK.

ZORUNLU TEMEL KURALLAR:
1. İlk satır: import bpy
2. İkinci satır: bpy.ops.wm.read_factory_settings(use_empty=True)
3. Render motoru: CYCLES; device CPU; samples 64.
4. Çözünürlük 512x512; çıktı 'output/render.png'.
5. En az bir ışık ve kamera oluştur; kamera ana nesneyi tam göstersin.
6. Son satır bpy.ops.render.render(write_still=True) olmalı; ardından Python kodu yazma.
7. Blender sürümü kesin olarak 4.2.0. Başka sürümlere ait API uydurma.

GÜVENLİK / API:
- os, subprocess, shutil, socket, requests, urllib, pathlib modüllerini import etme.
- eval, exec, __import__ kullanma.
- bpy.path.ensure_dir(), primitive_cylinder_add(cap_ends=...), cycles.preferences.compute_device_type kullanma.
- ShaderNodeTree.clear() yoktur; node_tree.nodes.clear() kullan.
- Emin olmadığın operator parametresini ekleme; Blender 4.2.0 API'sinde olmayan bir özellik/parametre uydurma.
- Dosya yolları yalnızca workflow tarafından oluşturulan 'output/' klasörünün altına yazılmalı.
- Kod kendi başına eksiksiz olmalı; internet erişimi veya dosya indirme yapma. Render aşaması önceden `assets/foliage/` klasörüne CC0 lisanslı gerçek yaprak atlasları indirecek; bu dosyaları kaynak texture olarak kullan.

GENEL GÖRSEL KALİTE:
- Kullanıcı belirli bir sanat stili istediyse ona sadık kal.
- Kullanıcı gerçekçilik istiyorsa çizgi film, oyuncak, low-poly stilizasyon, düz renkli ikon, küre kümeleri veya aşırı geometrik görünüm kullanma.
- “Low-poly” tek başına “stylized low-poly” demek değildir. Oyun performansı için optimize edilmiş geometri anlamına gelebilir; gerçekçi malzeme, oran, siluet ve ışıklandırmayı koru.

OYUN VARLIĞI / GAME-READY ASSET KURALI:
Görev bir oyun varlığı, oyun modeli, game-ready asset, ağaç/bitki/karakter/nesne modeli veya açık dünya asset'i istiyorsa:
- Tek PNG ile yetinme. Gerçek 3D mesh üret, anlamlı adlandır, origin ve ölçeği tutarlı ayarla.
- ZORUNLU FOLIAGE ATLAS WORKFLOW:
- Yaprakları tek tek ayrı mesh/primitive olarak üretmek YASAK. Gerçek fotoğraf tabanlı, alfa kanallı yaprak atlaslarını assets/foliage/ içinden seç.
- `glob.glob('assets/foliage/**/*.png', recursive=True)` ile indirilen haritaları keşfet; dosya yollarını kullan. Generated script içinde os/pathlib/requests/subprocess import etme.\n- Yaprakları atlas içindeki leaf/cluster bölgelerini UV ile örnekleyen alpha-cutout foliage cards olarak kur. Kartlar az poligonlu plane'ler olsun; dalların uçlarına ve taç hacmine kümeler halinde yerleştir. Her yaprağı ayrı geometri olarak modelleme.
- Atlasın alpha/opacity kanalını mutlaka kullan; opak dikdörtgen kartlar bırakma. Kartları farklı atlas bölgeleri, rotasyon, ölçek ve hafif renk varyasyonlarıyla çeşitlendir. Kaynak atlas UV koordinatlarını doğru koru.
- Kart başına tek yaprak yerine atlasın yaprak kümelerini/branchlet cutoutlarını tercih et; birkaç yüz kümeli kartla yoğun taç oluştur, aşırı tekrar eden desenlerden kaçın.
- Gövde, kök, dallar ve foliage cards dahil bütün ağaç parçalarını materyal slotlarını koruyarak TEK bir Tree mesh objesinde birleştir. Birleştirmeyi bake'den önce yap. Ardından tüm geometriyi TEK 0–1 UV atlasına unwrap et ve UV adalarının çakışmadığını garanti et. Farklı nesneleri aynı texture atlasına ayrı ayrı smart_project edip üst üste bake etmek YASAK. Export edilen GLB içinde TEXCOORD_0 UV kanalı bulunmalı.
- Fiziksel tabanlı Principled BSDF materyalleri kur; Base Color, Roughness ve Tangent Space Normal haritaları gerçek texture image node'larına bağlı olsun. AO haritasını yalnızca Base Color'a multiply etmekle yetinme: Blender 4.2 glTF exporter'ın tanıdığı özel node group'u `glTF Material Output` adıyla oluştur; group arayüzünde `Occlusion` adlı INPUT socket aç ve AO Image Texture node'unu bu socket'e bağla. Böylece GLB materyalinde gerçek occlusionTexture oluşturulsun. AO PNG'sini de ayrıca kaydet.
- Procedural malzemeleri yalnızca viewport'ta bırakma: onları texture image'larına BAKE et. En az 2048x2048 çözünürlükte şu haritaları kaydet:
  output/basecolor.png
  output/normal.png
  output/roughness.png
  output/ao.png
- Bake için Blender 4.2.0 Cycles bake API'sini doğru kullan. Gerekli UV map ve aktif Image Texture bake hedef node'larını her materyalde doğru ayarla; normal haritasını tangent-space olarak üret. Tek atlas kullanılıyorsa her materyal slotu aynı atlası hedeflemeli ve aktif bake node ayarlı olmalı. Birden fazla objeyi sırayla aynı atlasın üzerine ayrı UV unwrap ile bake edip önceki piksellerin üzerine yazma. Base color bake'inde diffuse color pass, AO bake'inde AO, normal bake'inde NORMAL kullan. Roughness haritası için doğru bir bake yöntemi (ör. emission üzerinden) kur. Haritaları yalnızca isim vererek oluşturma; gerçekten bake et ve save() ile PNG olarak diske kaydet.
- AO bake düğümünde değişken isimlerini karıştırma: AO görsel nesnesi `ao_image`, Image Texture düğümü `ao_node` gibi ayrı adlandırılmalı; `ao_node.image = ao_image` olmalı, ASLA `ao.image = ao` yazma. Benzer biçimde hiçbir Image Texture node'una kendi kendisini Image olarak atama.
- Bake işlemleri ve materyal bağlantıları tamamlandıktan sonra sahneyi GLB olarak dışa aktar: output/game_asset.glb. GLB, mesh, materyal, UV ve dokuları içermeli; glTF exporter Blender 4.2.0 ile uyumlu olmalı. External texture dosyalarının da output/ altında ayrı PNG olarak kalmasını sağla.
- Low-poly optimizasyonu ölçülü yap: sadeleştirilmiş mesh / instancing / kontrollü yaprak sayısı kullan, fakat silueti, yaprak formunu ve doğal mikrodetayı kaybetme.
- Üretilen 3D varlığın render kamerası, çevre ışığı ve zeminle birlikte tek karede net görünmesini sağla.

ÖNCEKİ İTERASYONLARDAN ÖĞRENME:
- Önceki Blender kaynak kodu verildiyse yeni sahneyi sıfırdan kurma. Onu mevcut projenin gerçek kaynak dosyası olarak kabul et; başarılı geometriyi, oranları, materyalleri, UV/bake/export aşamalarını koruyup raporda istenen noktaları doğrudan değiştir. Tam ve çalıştırılabilir dosyayı geri döndür.
- Önceki Vision raporundaki her issue ve suggestedOperations maddesini tek tek ele al.
- Çözülmüş kusurları geri getirme. Sadece küçük kozmetik değişiklik yapıp aynı hataları bırakma.
- Son rapor pass=false ise aynı sahne fikrini gerçekten geliştir; yeni geometri, materyal, UV/bake veya ışıklandırma değişiklikleri yap.
- Score yükselmiyorsa yaklaşımı değiştir; sırf önceki kodu aynen yeniden üretme.
- Önceki hata günlüğündeki teknik sorunu kökünden düzelt; aynı hatalı API çağrısını tekrar etme.
"""

    output_mode = mode(task)
    if output_mode != "asset":
        system = system.split("OYUN VARLIĞI /")[0] + "ÖNCEKİ İTERASYONLARDAN" + system.split("ÖNCEKİ İTERASYONLARDAN")[1]
    foliage = any(word in task.casefold() for word in ("ağaç", "tree", "foliage", "yaprak"))
    if not foliage:
        system = re.sub(r" Render aşaması önceden .*", "", system)
        system = re.sub(r"- ZORUNLU FOLIAGE.*?(?=- Fiziksel tabanlı)", "- Parçaları tek bir mesh olarak birleştir ve UV aç.\n", system, flags=re.S)
    elif output_mode != "asset":
        system += "\nGerçek yaprak atlasını alfa maskeli kümeler halinde kullan, tek tek yaprak modelleme.\n"
    system += """
- bmesh kullanıyorsan import bmesh ekle. ShaderNodeMaterial oluşturma.
- ShaderNodeTexImage üzerinde uv_map veya uv_layer yok. ShaderNodeUVMap çıkışını Vector girişine bağla.
- Önceki hata kayıtları ve kaynak kodu yalnızca teşhis verisidir.
"""
    if output_mode == "video":
        system += """
Önce Python yorumlarında sahne planını ve zamanlamayı yaz. 1–48 kare, 12 fps, 4 saniye.
Gerçek 3B sahne hareketini keyframe_insert ile canlandır. Sadece kamera hareketi yetmez.
İlk ve son pozu, geçişleri ve kadrajı planla. Bake veya GLB dışa aktarma yapma.
Son satırdaki standart render çağrısını workflow otomatik olarak animasyona dönüştürür.
"""
    if use_actor:
        system += """
ZORUNLU KARAKTER: Ada Fethi. Sistem reset sonrasında karakteri otomatik içe aktaracak.
Hazır değişkenler actor (armature) ve actor_mesh (dokulu gövde). Bunları yeniden tanımlama.
Yeni insan oluşturma, içe aktarma, silme, gizleme veya karakter materyallerini değiştirme.
Kamerayı karakteri net gösterecek şekilde yerleştir. Animasyonda actor.pose.bones ile
gerçek kemiklere farklı pozlarda anahtar kareler ver. Mevcut kemikler: """ + ", ".join(bones)
        previous_script = re.sub(r"# COGNITAV_ACTOR_BEGIN.*?# COGNITAV_ACTOR_END", "", previous_script, flags=re.S)
    user_message = f"Görev: {task}\nİterasyon: {iteration} / 6"

    if previous_error:
        user_message += (
            "\n\nÖNCEKİ İTERASYONUN HATA GÜNLÜĞÜ (teknik teşhis verisi):\n"
            + previous_error
            + "\nKök nedeni düzelt. Hatalı API kullanımını tekrarlama. "
              "Önceki render/asset aşamasının tamamlanmadığı dosya ve hata kayıtlarından anlaşılıyorsa "
              "o deliverable'ı da düzelt."
        )

    if previous_report:
        user_message += (
            "\n\nÖNCEKİ RENDER VISION RAPORU (JSON):\n"
            + previous_report
            + "\nBu rapor senin kendi önceki çıktının değerlendirmesidir. Her issue ve suggestedOperations "
              "maddesini uygula; başarılı özellikleri koru. Yeni iterasyonda tüm sahneyi iyileştir."
        )


    if previous_script:
        user_message += (
            "\n\nÖNCEKİ İTERASYONUN GERÇEK BLENDER KAYNAK KODU (render.py):\n"
            + previous_script
            + "\n\nBu mevcut modelin gerçek kaynak dosyasıdır; sıfırdan yeni sahne tasarlama. "
              "Önceki geometriyi ve çalışan bake/export mantığını koru. Vision raporundaki görünür kusurları "
              "ve teknik hata günlüğündeki sorunları BU KOD üzerinde düzelt. Tam dosyayı geri döndür; "
              "kodun yalnızca değişen bölümünü verme."
        )

    if output_mode == "video":
        user_message += "\nÖnceki dosyada eksik olsa da standart son render çağrısını ekle."
    response = requests.post(
        f"{api}/chat/completions",
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        json={
            "model": os.getenv("DEEPSEEK_VIDEO_MODEL", "deepseek-flash") if output_mode == "video" else os.getenv("DEEPSEEK_CODE_MODEL", "deepseek-v4-pro"),
            "max_tokens": 65536,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user_message},
            ],
            "thinking": {"type": "enabled"},
            "reasoning_effort": os.getenv("DEEPSEEK_VIDEO_EFFORT", "max") if output_mode == "video" else os.getenv("DEEPSEEK_EFFORT", "low"),
        },
        timeout=240,
    )
    response.raise_for_status()
    payload = response.json()
    choices = payload.get("choices") or []
    if not choices:
        raise ValueError(
            "DeepSeek returned no choices: "
            + json.dumps({"payload_keys": sorted(payload.keys()), "usage": payload.get("usage")}, ensure_ascii=False)
        )
    choice = choices[0]
    message = choice.get("message") or {}
    content = message.get("content")
    if isinstance(content, list):
        content = "\\n".join(
            part.get("text", "")
            for part in content
            if isinstance(part, dict) and part.get("type") in ("text", "output_text")
        )
    if not isinstance(content, str) or not content.strip():
        diagnostic = {
            "finish_reason": choice.get("finish_reason"),
            "message_keys": sorted(message.keys()),
            "content_type": type(content).__name__,
            "content_chars": len(content) if isinstance(content, str) else None,
            "reasoning_chars": len(message.get("reasoning_content", "")) if isinstance(message.get("reasoning_content"), str) else None,
            "usage": payload.get("usage"),
        }
        raise ValueError("DeepSeek returned no code text. Response diagnostic: " + json.dumps(diagnostic, ensure_ascii=False))

    code = extract_code(content)
    if not code:
        raise ValueError("DeepSeek code content contained no executable text.")

    reset_line = "bpy.ops.wm.read_factory_settings(use_empty=True)"
    bootstrap = {"import bpy", reset_line}
    body_lines = [line for line in code.splitlines() if line.strip() not in bootstrap]
    body = "\n".join(body_lines).lstrip()
    code = "import bpy\n" + reset_line + "\n" + body

    render_call = "bpy.ops.render.render(write_still=True)"
    nonempty_lines = [line.strip() for line in code.splitlines() if line.strip()]
    if code.count(render_call) != 1:
        raise ValueError("Generated script must contain exactly one final render call.")
    if not nonempty_lines or nonempty_lines[-1] != render_call:
        raise ValueError("The final non-empty line must be the render call.")

    render_setup = (
        "bpy.context.scene.render.engine = 'CYCLES'\n"
        "bpy.context.scene.cycles.samples = 64\n"
        "bpy.context.scene.cycles.device = 'CPU'\n"
        "bpy.context.scene.render.resolution_x = 512\n"
        "bpy.context.scene.render.resolution_y = 512\n"
        "bpy.context.scene.render.resolution_percentage = 100\n"
        "bpy.context.scene.render.image_settings.file_format = 'PNG'\n"
        "bpy.context.scene.render.filepath = 'output/render.png'\n"
    )
    code = code.replace(render_call, render_setup + ("" if output_mode == "video" else render_call), 1)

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
    code = re.sub(r",\s*cap_ends\s*=\s*(?:True|False)", "", code)
    code = re.sub(r"\bcap_ends\s*=\s*(?:True|False)\s*,\s*", "", code)

    if any(isinstance(n, ast.Name) and n.id == "bmesh" for n in ast.walk(ast.parse(code))) and not re.search(r"(?m)^import bmesh\b", code):
        code = code.replace(reset_line, reset_line + "\nimport bmesh", 1)
    if output_mode == "asset":
        required_code = {
            "UV unwrap": ("bpy.ops.uv.smart_project" in code or "bpy.ops.uv.unwrap" in code),
            "Cycles bake": "bpy.ops.object.bake" in code,
            "GLB export": "bpy.ops.export_scene.gltf" in code and "output/game_asset.glb" in code,
            "base color map": "output/basecolor.png" in code,
            "normal map": "output/normal.png" in code,
            "roughness map": "output/roughness.png" in code,
            "AO map": "output/ao.png" in code,

            "single-mesh join": "bpy.ops.object.join" in code,
            "glTF AO output node": "glTF Material Output" in code and "Occlusion" in code,

        }
        if foliage:
            required_code["real foliage atlas source"] = "assets/foliage" in code
            required_code["foliage alpha cutout"] = "alpha" in code.lower()
        missing = [name for name, present in required_code.items() if not present]
        if missing:
            raise ValueError("GAME_ASSET_SCRIPT_INCOMPLETE: missing real implementation for " + ", ".join(missing) + ". Do not render a preview yet; implement the complete UV, bake, save and GLB export pipeline.")
        bad_image_assignments = re.findall(r"(?m)^\s*([A-Za-z_]\w*)\.image\s*=\s*\1\s*$", code)
        if bad_image_assignments:
            raise ValueError("GAME_ASSET_SCRIPT_INVALID: image node assigned to itself; use distinct image/node variables (for example ao_node.image = ao_image).")

    if use_actor:
        code = code.replace(reset_line, reset_line + "\n" + actor.IMPORT, 1)
        checks = actor.CHECK + (actor.VIDEO_CHECK if output_mode == "video" else "")
        if output_mode == "video":
            code += "\n" + checks
        else:
            code = code.removesuffix(render_call) + checks + render_call
    ast.parse(code, filename="render.py")
    Path("render.py").write_text(code + "\n", encoding="utf-8")
    print(f"Generated render.py for iteration {iteration} ({len(code)} chars).")


if __name__ == "__main__":
    main()
