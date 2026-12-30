# Canlı deprem rotası: kullanım

1. Terminalde `bash canli/baslat.sh` yaz. Sayfa kendiliğinden açılır (http://127.0.0.1:8780). Harita yarım dakikada, 3B şehir 1–2 dakikada hazır olur.
2. Üstten aracı seç: 7,9 m tır ya da 5,2 m araç. Açık mavi yollara girebilir, noktalı yollara giremez.
3. Haritada önce A'ya, sonra B'ye tıkla. Nokta en yakın girilebilir yola oturur; kaç metre kaydığı sağda yazar.
4. Model o anda uydu fotoğrafını kare kare tarar. Kırmızı: yıkık işareti, turuncu: belki yıkık (yakınlaşınca yüzdesi görünür). Siyah yol kapalı, sarı yol belirsiz, koyu örtü taranmadı.
5. Mavi rota çizilir: tırın kendi planlayıcısının seçtiği yoldur. Yanında metresi ve kaç **dar manevra** (ileri-geri dönüş) gerektiği yazar. Açık yol yoksa "Açık rota yok" yazar, rota çizilmez.
6. "Yoldaki engeller"den seç: Rastgele (tohumu yazar, aynı tohum aynı engeller), Ben koyayım (rotaya tıkla ekle, engele tıkla sil), Engelsiz. Tır bunları bilmez.
7. "Sürüşü başlat"a bas. Önce rotanın bütün çevresi yüklenir: **"Çevre yükleniyor: %…"** (çoğunlukla 10–25 sn). Süre, her şey yerleşip tır yola çıkınca başlar.
8. Solda tırın yeri, izi ve B'ye kalan metre; sağda 3B görüntü (Arkadan / Yukarıdan / Önden) ve olaylar.
   - Yolda yeni rota gerekirse nedeni yazar ("Tır rotayı değiştirdi: …"). Tır durur, **"Yeni yolun çevresi yükleniyor"** yazar, sonra sürer. Bu bekleme yolculuk süresine sayılmaz.
   - Tır A'dan çıkacak dönüş bulamazsa A aynı yolda kaydırılır (en çok 3 kez); kaç metre kaydığı yazar.
   - Görüntü kesilirse son kare soluklaşır, üstünde neden yazar; bağlantı kendiliğinden yenilenir.
   - "Durdur" sürüşü keser. Yolculuk en çok 10 dakika sürer.
9. Sonda karne çıkar: vardı mı, metre, süre, yükleme beklemesi (ayrı), çarpma, modelin kaçırdığı ve yanlış kapattığı yol (yalnız bilinen yerde).
10. Kapatmak için terminalde Ctrl+C: sunucu ve CARLA birlikte kapanır.

**Yalnız harita ve rota:** `bash canli/baslat.sh --surussuz` (CARLA açılmaz). **Sıfırdan kurulum:** `temiz_seed1.pth` dosyasını `veri/canli/model/` içine koy, sonra `bash canli/kur.sh`. **Sorun olursa:** `logs/canli/sunucu.log`.

**Ortak repoda olmayanlar** (elle konur): model dosyası `veri/canli/model/temiz_seed1.pth`, OSM–CARLA harita çevirici `hazir_kod/osm_xodr.py`, 3B enkaz için `veri/maras_gercek_yikik.geojson`, `veri/afet-rota/` (ortak reponun kökü: `dr/`, `scripts/`, `docs/`), CARLA 0.9.16. Uydu, bina ve yol verisini `bash canli/kur.sh` indirir.

Model işaretleri kesin değildir. Yollar OpenStreetMap'ten, hasar uydu görüntüsünden gelir. Bu bir benzetimdir; sahada denenmedi.

**Ekran kaydı** (sistem açıkken): `ortam_web/bin/python canli/kayit_al.py A_enlem,boylam B_enlem,boylam tohum`. `videolar/canli_deneme2.mp4` kesilmemiş, `videolar/canli_sunum.mp4` beklemeleri kesik kayıttır.
