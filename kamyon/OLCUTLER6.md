# Altıncı tur ölçütleri: canlı deprem rota sistemi (29 Aralık 2026)

Bu dosya ölçümlerden ve yeni koddan ÖNCE yazıldı ve commit edildi. Sonuca bakarak değiştirilmez. Dal: `canli`. Push yok.

## Değişmez kurallar
1. **Hazır hasar bilgisi yasak.** Rota tarafı `maras.geojson`, `islahiye.geojson`, EMSR haritası, `maras_gercek_yikik.geojson` ya da önceden hesaplanmış bir model çıktısı okuyamaz. Test: bu dosyalar yokken sistem aynen çalışır.
2. **Model yeniden eğitilmez.** `temiz_seed1` (SHA256 `255619f0…e3331`). Eşik T = 0,60 (`docs/model_esik.json`, İslahiye'de seçilmişti), 3 m pay ve S7 kuralı aynı kalır.
3. Serbest girdiler: OpenStreetMap yolları (5 Şubat 2023), Microsoft bina yerleri. Yollar uydudan çıkarılmaz.
4. Dokunulmaz: `beyin/`, `sim_hafif/`, `ortak/`, `yaya_sinavi/`, `veri/afet-rota` kodu. Yeni kod `canli/` içinde.
5. 70000–79999 tohumları yasak. 90000–90019 yalnız son sınavda, kod dondurulduktan sonra bir kez.

## Aşama 0: keşif (en çok 2 saat) → `KESIF6.md`
Merkez 37.5800, 36.9328; 3 × 3 km (olmazsa 2 × 2 km ve nedeni).

| # | Ölçülen | Ölçüt |
|---|---|---|
| a | 10300100E291D100 çekiminin 031131233233 ve 031133011011 karoları birleşince dikiş ve boş piksel | alan kaplanıyor; eksik yer aynı günün 10300100E19A4400 çekiminden |
| b | Görüntü – bina haritası kayması (`dr/kayma.py`), modelden önce | düzeltmeden sonra kalan medyan ≤ 3 m (`kayma_olc.py` sınırı) |
| c | **Model denetimi:** eski 1 km'de 10300100E19A4400 ile canlı koşu | 85 işaretli (69 kapat, 16 belirsiz); en çok 2 bina fark. **Tutmazsa DUR** |
| d | Bütün alanda model süresi; CARLA açıkken bellek | yalnız ölçüm |
| e | 3 × 3 km yol ağı CARLA'da açılıyor mu, kare/sn | yalnız ölçüm; binalar tırın ~250 m çevresinde |
| f | 7,9 m tır ve 5,2 m araç: manevrayla ulaşılabilen yol oranı | yalnız ölçüm |

## Aşama 1: canlı hasar ve rota sayfası
| # | Ölçüt |
|---|---|
| i | Tıklamadan rotaya ≤ 60 sn, 20 rastgele A-B'nin en az 18'inde |
| ii | 2022-07-26 (10300100D797E100) işaret sayısı ≤ 0,5 × deprem sonrası, iki görüntünün ortak alanında |
| iii | 1. kuralın testi geçiyor |

## Aşama 2: 3B kopya
| # | Ölçüt |
|---|---|
| iv | Rastgele 20 yol noktasında harita–CARLA yer hatası: medyan ≤ 2 m, en büyük ≤ 3 m |
| v | 3B enkaz modelin işaretlerinden konmaz; rota tarafı 3B gerçeği okuyamaz (test) |
| vi | Rastgele 2–4 engel tohumla birebir tekrarlanır; elle ekle/sil ve engelsiz seçeneği çalışır |

## Aşama 3: canlı sürüş (kod dondurulduktan sonra BİR KEZ, tohum 90000–90019)
| # | Ölçüt |
|---|---|
| vii | 20 rastgele A-B, rastgele engellerle, CARLA'da, T5: çarpma 0 |
| viii | Varış ≥ 14/20. "Rota yok" ayrı sayılır. Yolculuk sınırı 10 dakika |

Tutmazsa sonuç olduğu gibi yazılır.

## Aşama 4: teslim
`canli/baslat.sh`, `canli/KULLANIM.md`, `RAPOR6.md`, testler, `videolar/canli_deneme.mp4`, bağımsız denetim.
