# Yedinci tur ölçütleri: canlı sistemin son düzeltme turu (30 Aralık 2026)

Bu dosya ölçümlerden ve yeni koddan ÖNCE yazıldı ve commit edildi. Sonuca bakarak değiştirilmez. Dal: `canli`. RAPOR6'daki 9/20 sonucu olduğu gibi kalır. Bu turdan sonra sistem dondurulur; yeni özellik eklenmez.

Amaç: çevre tamamen yüklendikten sonra yola çıkılması, 3B görüntünün kaybolmaması, tırın ekranda çizilen rotayı sürmesi ve hedefe daha sık varması.

## Kurallar
1. `OLCUTLER6.md`'deki değişmez kurallar aynen geçerli: hazır hasar bilgisi yasak; model, eşik ve S7 aynı; `beyin/`, `sim_hafif/`, `ortak/`, `yaya_sinavi/` ve `veri/afet-rota` kodu değişmez. Düzeltmeler `canli/` içinde.
2. 70000–79999 ve 90000–90019 tohumları yasak. Geliştirme yalnız 0–99.
3. 91000–91019 ve 92000–92019 yalnız son sınavda, kod dondurulduktan sonra bir kez.
4. Aynı sorunda en çok 3 yol denenir. Her düzeltmeden sonra testler koşulur.

## Düzeltmeler
| # | Sorun | Kabul |
|---|---|---|
| 1 | 3B görüntü sürüşün ortasında kayboluyor (`videolar/canli_deneme.mp4`, 304. saniyeden sona kadar) | neden bulunur; görüntü kesilirse kendiliğinden geri gelir, gelmezse kutuda gerçek neden yazar; test |
| 2 | Çevre sürüş sırasında yükleniyor | yola çıkmadan rotanın tamamının çevresi yüklü (her yandan 250 m, zemin dokusu dahil); yüklenen parça yolculuk bitene kadar silinmez; sayfada "Çevre yükleniyor: %…"; görüntü oturmadan sürüş ve süre sayacı başlamaz; yeni rotada tır durup frende bekler ("Yeni yolun çevresi yükleniyor"), bekleme yolculuk süresine sayılmaz, ayrıca yazılır; dünya sürücünün haberi olmadan ilerlemez. **Tır hareket ederken yeni konan parça = 0**, kayıtlı; test |
| 2b | Ekran kartı belleği (8 GB) | ölçülür; sığmazsa önce zemin dokusu küçültülür, sonra 250 m → 180 m; yapılan yazılır |
| 3 | Çizilen rota ile sürülen rota farklı | sayfa rotayı tırın A'ya konacağı gerçek poz ve sürücünün kendi planlayıcısıyla hesaplar; tır başka rota seçerse sayfa "tır rotayı değiştirdi: neden" yazar |
| 4 | Dar kavşaklarda takılma | `canli/` içindeki araç rotasına manevra cezası: her ileri-geri manevra ek yol uzunluğu sayılır. Değer yalnız 0–99 tohumlarında, en çok 5 aday arasından seçilir, sonra sabitlenir. `dr/routing.py` edge_cost değişmez. Sayfada rotanın yanında dar manevra sayısı yazar |
| 5 | A'dayken takılma (90006) | 3B bina bilgisi rota tarafına sızmadan: sürücü ilk planı bulamazsa A aynı yolda ileri ya da geri kaydırılır, en çok 3 kez; kayma sayfada yazar |

## Son sınav (kod dondurulduktan sonra BİR KEZ, tek CARLA ile, kamera açık)
A-B kuralı, engeller ve 10 dakika sınırı RAPOR6'dakiyle aynı.

| # | Ölçüt | 7,9 m tır, tohum 91000–91019 | 5,2 m araç, tohum 92000–92019 |
|---|---|---|---|
| i | Çarpma | 0 | 0 |
| ii | Varış | en az 14/20 | en az 16/20 |
| iii | İlk çizilen rota ile sürücünün ilk rotası aynı | en az 18/20 | en az 18/20 |
| iv | 3B görüntü akışında 5 saniyeden uzun kesinti | hiçbir yolculukta yok | hiçbir yolculukta yok |
| v | Tır hareket ederken yeni konan parça | 0 | 0 |

Tutmazsa sonuç olduğu gibi yazılır; ölçüt değişmez, sınav yeniden koşulmaz.

**Önceden sabitlenen tanımlar:**
- "Aynı rota" (iii): sürücünün ilk rotasının geçtiği yolların listesi, çizilen rotanınkiyle aynı. A kaydırıldıysa sayfanın sürüşten önce çizdiği son rotaya bakılır.
- "Kesinti" (iv): yolculuk başından sonuna, sayfaya giden iki kare arasındaki gerçek süre. Tırın bilerek durduğu yükleme beklemeleri de sayılır: bu sırada da görüntü akmalı.
- "Hareket ederken" (v): tırın hızı 0,1 m/s'nin üstündeyken konan bina, moloz ya da zemin parçası.
- Yükleme beklemesi yolculuk süresine ve 10 dakikaya girmez; CSV'de ayrı sütundur.

## Teslim
`RAPOR7.md`, `videolar/canli_deneme2.mp4` (kesilmemiş), `videolar/canli_sunum.mp4` (beklemeler kesik), `canli/KULLANIM.md`, bağımsız denetim, ortak repoda `canli-sistem` dalı.
