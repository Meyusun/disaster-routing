# Aşama 0: keşif (29 Aralık 2026)

Alan: merkez 37.5800, 36.9328; 3 × 3 km (küçültmeye gerek olmadı). Betikler `canli/` içinde, ham çıktılar `logs/canli/` ve `veri/canli/` (git dışı).

| # | Ölçülen | Sonuç | Durum |
|---|---|---|---|
| a | 10300100E291D100, iki karo birleşik | 9830 × 9830 piksel (0,305 m). Karolar %10,4 örtüşüyor, örtüşen yerde ortalama fark 2,8 gri düzey; dikiş gözle görünmüyor. Boş piksel %0,029 (parlama kenarındaki siyah noktalar); aynı günün 10300100E19A4400 çekimiyle dolunca %0,006 | uygun |
| b | Kayma (modelden önce) | Sonra: 3,96 m güney, 0,30 m doğu; düzeltince kalan medyan 1,26 m. Önce (2022): 0,61 / 0,30 m; kalan 1,16 m. Eski 1 km: 3,35 / −0,61 m (kayıttakiyle aynı); kalan 1,10 m | sınır 3 m, tuttu |
| c | **Model denetimi** | Canlı koşu: **85 işaret, 69 kapat, 16 belirsiz; farklı bina 0**; olasılık farkı en çok 0,037 | **tuttu** (ikinci kurulumda, aşağıya bak) |
| d | Hız ve bellek | Bütün alan 121 kare: 8–9 sn. Ekran kartı: model 0,7 GB, CARLA + 3 km dünya 5,6 GB, masaüstüyle toplam **6,7 / 8,2 GB** (açılıştan hemen sonra, `logs/canli/bellek.txt`; sonra 2,7 GB'a düştüğü de görüldü). Ana bellek 12 / 32 GB. İki CARLA yan yana sınırda: sınav açılışında biri kapandı | yetiyor |
| e | 3 × 3 km CARLA'da | Yol ağı (379 km şerit, 61 MB OpenDRIVE) 32 sn'de açıldı; boş dünyada 252 adım/sn | açılıyor |
| f | Girilebilen yol | 7,9 m tır: tek hamlede %6,8, manevrayla **%80,4**. 5,2 m araç: %84,2 ve %90,1. Kısıtsız üst sınır %90,7. (İlk ölçüm %85,2 / %89,9 idi; tablo, sürücünün kendi manevra araması ve son sarkma payıyla, `canli/erisim.py`) | `veri/canli/harita/erisim_*.json` |

## c'de ilk koşu tutmadı; neden ve düzeltme
İlk canlı koşu 88 işaret verdi, 7 bina farklıydı. Eşik, pay ve kural değiştirilmedi; kurulum incelendi:
1. `segmentation-models-pytorch` 0.6.0 yerine belgelenen 0.5.0 kuruldu: sonuç değişmedi (etken değilmiş; yine de 0.5.0 kaldı).
2. Aynı ağırlık kayıttaki görüntü dosyasıyla koşuldu: 85/85, birebir. Yani model kurulumu doğruydu, **girdi görüntüsü farklıydı**.
3. Fark indirme yolundan geliyordu: pip'teki `rasterio` (GDAL 3.10.3) Maxar'ın JPEG karolarının renk kanalını başka çözüyor (en çok 15 gri düzey). OpenCV, Pillow ve torchvision ise kayıttaki pikselleri birebir veriyor.

Düzeltme: `canli/indir.py` ham karoları indirip OpenCV ile çözüyor. Yeniden indirilen kare kayıttakiyle birebir aynı; denetim bu kareyle yeniden koşuldu ve tuttu.

**Bundan çıkan sınır:** gözle görülmeyen bir renk farkı 85 işaretin 7'sini değiştirebiliyor. Eşiğe yakın binalarda işaret kırılgandır.
