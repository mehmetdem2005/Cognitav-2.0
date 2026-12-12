# Cognitav-2.0
## Blender AI Loop

Depo sahibi Issue yorumunda `/render ` ile istek gönderebilir. Actions üzerinden elle çalıştırmada 1–6 tur seçilebilir. Kod gönderimi AI döngüsünü başlatmaz.

- `/render video sabah ışığında açan çiçek` ile 4 saniyelik 512×512, 12 fps H.264 MP4 üretilir. Vision sıralı altı kareyi görür. Kare farkı kontrolü hareketin kalitesini garanti etmez.
- `/render game-ready asset gerçekçi ağaç` ile GLB ve dört adet 2K PBR haritası denetlenir.
- Diğer isteklerde varsayılan çıktı PNG'dir. Çıktılar Actions içindeki ai-loop-results paketindedir. PASS yoksa çalışma başarısız işaretlenir ve tanılama kayıtları korunur.

Video kod üretimi için Actions değişkenleri `DEEPSEEK_VIDEO_MODEL` ve `DEEPSEEK_VIDEO_EFFORT` varsayılan olarak deepseek-flash ve max kullanır. Diğer görevler için `DEEPSEEK_CODE_MODEL`, `DEEPSEEK_EFFORT` ve görsel inceleme için `DEEPSEEK_VISION_MODEL` ayarlanabilir.

Yerel çevrimdışı test için Blender, FFmpeg, Python, Pillow ve requests kurulu ortamda `python3 tests/video_smoke.py` çalıştırılır. Test gerçek model çağrısı yapmaz.

## Android önizlemesi ve kayıtlı karakter

Android uygulaması komutu panoya kopyalar ve GitHub Issue sayfasını açar. Göndermeden önce yorumu kontrol edin. Çalışmalar GitHub üzerinden izlenir. APK test anahtarıyla imzalanır. Yeni derlemeler farklı anahtar kullanabilir.

`/render [ada-fethi] video …` seçimi için çalıştırıcının `assets/characters/Ada-Fethi-Notr-Dokulu.glb` dosyasına erişmesi gerekir. Model bu depoda dağıtılmaz. Gizli GLB dosyalarını herkese açık depoya eklemeyin. Yerel çalıştırmada dosyayı bu konuma yerleştirin. Dosya yoksa veya SHA-256 uyuşmazsa üretim API çağrısından önce durur. Kemiklerin ve anahtar karelerin kontrolü, görüntüde kimliğin veya hareket kalitesinin kusursuz olduğunu kanıtlamaz.
