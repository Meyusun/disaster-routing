# Hedefler (V4) — TASLAK, 23 Aralık 2026

> Bu bir taslaktır. K-16 yazılıp Yusuf ve Kuzey onaylayınca `HEDEFLER.md`'nin yerine geçer.
> Adım 0–8'in "bitti sayılır eğer" şartları değişmedi. Yeni olan her şey **(yeni)** ile işaretli.

**Tek cümlelik amaç:** Deprem sonrası, A noktasından B noktasına giden bir yardım aracı için, hasarlı yollardan kaçan en iyi rotayı bulmak.

**En sondaki hayal (yeni):** Bir kamyon, bizim çizdiğimiz rotayla, depremden zarar görmüş bir şehrin simülasyonunda kendi kendine B noktasına varsın. Yolda uydunun göremediği bir engel görürse bunu sisteme bildirsin, yeni rota alsın.

## Üç aşama (yeni)

| Aşama | Ne | Ne zaman |
|---|---|---|
| A. Rota sistemi | Adım 0–8. Proje burada biter. | Şimdi |
| B. TEKNOFEST | Aşama A'nın sonucuyla afet yarışmasına katılmak | Belge işleri Ocak'ta başlar, demo Adım 8'den sonra |
| C. Otonom kamyon | Simülasyonda ayrı proje | Adım 8 bittikten sonra |

**Kurallar**
- Aşama A içinde bir adım bitmeden sonrakine geçilmez.
- Tek istisna (yeni): Aşama B'nin belge işleri (T0–T2) Adım 6–8 ile aynı anda yürüyebilir, çünkü başvuru tarihi beklemez. Kod işi yürütmez.
- Aşama C, Adım 8 bitmeden başlamaz.
- Yarışmaya Aşama A ile girilir. Kamyon yetişirse gösterime eklenir, yetişmezse başvuru bundan etkilenmez.

---

# Aşama A — Rota sistemi

## Adım 0: Temiz başlangıç — BİTTİ
- **Amaç:** V3'ten yalnız işe yarayan dosyalarla başlamak.
- **Bitti sayılır eğer:** `python -m pytest -q tests` komutunda kırmızı (FAILED) test olmamalı.

## Adım 1: Herkesin bilgisayarında çalışsın — BİTTİ SAYILDI
- **Amaç:** Proje tek bir bilgisayara bağlı kalmasın.
- **Bitti sayılır eğer:** İkinci kişi, sadece README'ye bakarak testleri ve `scripts.run_emsr`'yi çalıştırabiliyor.
- **Küçük eksik (yeni):** Yusuf'un laptopunda `disaster` ortamında `datasets` paketi kurulu değil, bu yüzden T6 testi orada düşüyor.

## Adım 2: Deprem günündeki yol haritası — BİTTİ
- **Amaç:** Depremden sonra yapılmış yolları o gün varmış gibi saymamak.
- **Bitti sayılır eğer:** `load_graph` bir `tarih` parametresi alıyor ve bugünkü harita ile 2023 haritası arasındaki yol sayısı farkı raporlanabiliyor.
- **Düzeltilecek:** Yol uzunluğu iki kez sayılıyor. "77 km fark" yaklaşık 39 km (K-15).

## Adım 3: Uzman hasar haritası — BİTTİ (K-11)
- **Amaç:** Hasarı güvenilir bir kaynaktan almak (Copernicus EMSR648).
- **Bitti sayılır eğer (K-11):** Elle indirilen ZIP'ler `python -m scripts.fetch_emsr EMSR648 --yerel <ZIP'ler> --hedef data/emsr648_indirilen` ile açılıyor ve `run_emsr AOI17` aynı sonucu veriyor (hasarsız 4270 m, R=25 m için 4522 m).

## Adım 4: Fay hattı katmanı — BİTTİ
- **Amaç:** Fayın yırttığı yolları kapatmak.
- **Bitti sayılır eğer:** Fay hattının kestiği yollar kapanıyor ve bunu gösteren bir test var.
- **Eksik test:** 20 m kuralını koruyan test yok.

## Adım 5: Sıvılaşma katmanı — BİTTİ
- **Amaç:** Zemini yumuşayan yolları "yavaş" saymak. Yol kapatılmaz, gecikme eklenir.
- **Bitti sayılır eğer:** Seçilen eşik ve gecikme değeri gerekçesiyle yazılı ve kaç yolun etkilendiği raporlanıyor.
- **Düzeltilecek:** "45,5 km" yaklaşık 25 km (K-15). Gecikme formülünü koruyan test yok.

## Adım 6: Hasar modelini sahada çalışır hale getir — ŞU AN BURADAYIZ
- **Amaç:** Uzman haritası gelmeden, yıkık binaları uydu fotoğrafından modelin kendisi bulsun.
- **Sorun:** Eski model enkazsız fotoğrafta (84), enkazlı fotoğraftan (69) daha çok alarm verdi.
- **Bitti sayılır eğer:** Aynı ayarlarla, enkazsız görüntüdeki tespit sayısı enkazlı görüntüdekinden açıkça az. Bu, 3 tohumun hepsinde geçerli.

| Ara adım | Ne | Durum |
|---|---|---|
| 6a | Yeni veri: BRIGHT etiketleri + Maxar fotoğrafları | Bitti |
| 6b | Ceza formülünü düzeltmek | Bitti |
| 6c | İlk yeniden eğitim | Bitti, model zayıf (İslahiye Dice 0,057–0,157) |
| 6d (yeni) | Teşhis: model nerede yanılıyor? | Bitti: karlı zemindeki ağaçları enkaz sanıyor, eğitim verisine Kahramanmaraş karışmış |
| 6e (yeni) | Temiz veriyle yeni model, 3 tohum (K-12) | Sırada |
| 6f (yeni) | Son test: enkazsız ve enkazlı fotoğraf karşılaştırması | 6e'den sonra |

- **6e çıktısı:** Süzgeçli ve süzgeçsiz sonuç tek tabloda, enkazı bulma oranı (recall) ile birlikte.
- **6f kuralı:** Enkazsız kontroller Kahramanmaraş 2022-07-26 ve Adıyaman 2023-01-18, ek kontrol KATE "önce" mozaiği (K-14). Bu yerlere 6e bitene kadar dokunulmaz.
- **Model yine yetmezse:** Sistem uzman haritasıyla çalışmaya devam eder. Bu bir karar olarak yazılır ve tezde dürüstçe anlatılır.

## Adım 7: "Emin değilim" bilgisi — ÇALIŞIYOR, EKSİĞİ VAR
- **Amaç:** Sistem bilmediğini saklamasın. En kısa ve en güvenli olmak üzere iki rota sunsun.
- **Bitti sayılır eğer:** Program iki rotayı ve aralarındaki uzunluk farkını veriyor ve bunun bir testi var.
- **Kalan işler (gece denetimi, 23 Aralık):**
  1. `run_belirsiz` yol bulamayınca çökmesin, "açık yol yok" desin (AOI16, AOI04, 2023 haritası).
  2. İki rotanın farkını komut satırı da yazsın, testi olsun.
  3. "En kısa" rota aslında en ucuz rota. Adı ya da hesabı düzeltilsin.
  4. Modelin düşük olasılıkları "belirsiz" olarak bağlansın (Adım 6 başarılı olursa).

## Adım 8: Web sayfasında harita — ÇALIŞIYOR, EKSİĞİ VAR (PROJE BİTER)
- **Amaç:** Kod bilmeyen biri de rota alabilsin.
- **Bitti sayılır eğer:** Komut satırı bilmeyen biri sayfayı açıp rota alabiliyor.
- **Kalan işler (gece denetimi, 23 Aralık):**
  1. Sayfa çift tıklamayla açılsın.
  2. Rota tıklanan noktadan uzakta başlıyorsa sayfa bunu söylesin (şu an 1,4 km'ye kadar uzak olabiliyor).
  3. Bölge hızlı değiştirilince yanlış harita kalmasın, hata olunca sayfa "yükleniyor"da takılmasın.
  4. Asıl işlevleri (güvenli rota, tarih, tıklama) koruyan testler eklensin.
- **Deneme (yeni):** Projeyi bilmeyen biri sayfayı açıp yardım almadan rota alsın.

---

# Aşama B — TEKNOFEST (yeni)

**Hedef yarışma:** İnsanlık Yararına Teknoloji Yarışması, Afet Yönetimi kategorisi, üniversite seviyesi.

**Bilinenler (TEKNOFEST sayfaları, 23 Aralık 2026'da bakıldı):**
- 2027 takvimi henüz açıklanmamış. Şu an yalnız denizcilik yarışmaları (Mavi Vatan) açık.
- Son başvuru 2025'te 1 Mart, 2026'da 28 Şubat'tı. 2027'de de Şubat sonu olabilir; bu bir tahmin.
- Takım en fazla 6 kişi (danışman hariç).
- 2025'te puanın %10'u ön değerlendirme formundan, %70'i prototip ve final sunumundan geliyordu.

**Bilinmeyen:** 2026'da ilkokul, ortaokul ve lise için ayrı sayfalar bulundu, üniversite sayfası bulunamadı. Üniversite seviyesinin 2027'de hangi adla açılacağı doğrulanmalı.

| Adım | İş | Bitti sayılır eğer |
|---|---|---|
| T0 Keşif | 2027 şartnamesini bul, üniversiteye açık mı bak | Şartname elimizde ve "katılıyoruz / katılmıyoruz" kararı yazılı |
| T1 Takım | Üyeler, kaptan, danışman; Ozan Hoca'ya sor | Başvuru sistemde tamamlandı |
| T2 Ön rapor | Sorun, çözüm, yenilik, plan, bütçe | Rapor son tarihten önce yüklendi |
| T3 Prototip | Web haritası jüriye hazır | 5 dakikalık gösterim, internet kesikken de baştan sona 3 kez hatasız yapıldı |
| T4 Sunum | Yarı final ve final sunumu | Prova yapıldı, olası jüri soruları cevaplandı |

**Anlatacağımız yenilik:** Bina hasarını yolun geçilebilirliğine çevirmek, fay ve sıvılaşmayı eklemek, emin olmadığı yolu açıkça göstermek.

**Dikkat edilecekler**
- Model sahada kanıtlanmadan "sistem sahada çalışıyor" denmez.
- Uzman haritasıyla yapılan gösterim "model sonucu" diye sunulmaz.
- Maxar görüntüleri ticari kullanıma kapalı (CC BY-NC 4.0). Şartnamenin fikri haklar ve ödül maddeleri bu gözle okunur.
- Web haritasının arka planı şu an internet istiyor. T3 için çevrimdışı çözüm gerekir.

---

# Aşama C — Otonom kamyon simülasyonu (yeni ayrıntı, ayrı proje)

**Amaç:** Kamyon hazır çizgiyi körü körüne izlemesin. Engeli kendisi görsün, küçükse yanından geçsin, yol kapalıysa sisteme bildirip yeni rotayla devam etsin.

```
Gerçek uydu fotoğrafı → hasar → rota → kamyon simülasyonda sürer
                                  ↑                │
                                  └── "yol kapalı" ┘
```

**Seçimler (Yusuf, 23 Aralık 2026; Kuzey'in onayı bekleniyor):** dorsesiz kamyon, kurallarla sürüş, kamyon kendi karar verir, hasar gerçek uydu fotoğrafından gelir, sürüş aynı yerin 3 boyutlu kopyasında yapılır.

Aşağıdaki sayılar öneridir. S0'dan sonra bir kararla kesinleşir.

| Adım | İş | Bitti sayılır eğer |
|---|---|---|
| S0 Keşif | CARLA bizim bilgisayarlarda çalışıyor mu? | Hazır şehirde kamyon 10 dakika çökmeden, saniyede en az 10 kareyle sürüyor; değilse "olmaz" kararı ve başka aday yazılı |
| S1 Sürüş | Engelsiz yolda A'dan B'ye | 10 denemenin en az 9'unda çarpmadan vardı |
| S2 Engel | Yolun bir kısmı enkazlı, şerit değiştir | 10 farklı engelin en az 8'inden değmeden geçti |
| S3 Kapalı yol | Kapalı yolu gör, bildir, yeni rotayla dön | 5 senaryonun en az 4'ünde B'ye yeni rotayla vardı |
| S4 Gerçek mahalle | Yaklaşık 500 m'lik gerçek mahallenin 3 boyutlu kopyası, enkazıyla | Rota haritasındaki her yol simülasyonda da var, konum farkı en çok 2 m |
| S5 Bütün zincir | Gerçek fotoğraf → hasar → rota → sürüş | Uydunun kaçırdığı en az bir engeli kamyon buldu, bildirdi ve yine B'ye vardı |

**Asıl kanıt (S5):** Aynı yolculuk iki kez yapılır: kamyon bildirim yaparken ve yapmazken. Aradaki fark projenin katkısıdır.

**Bilinen riskler**
- Yusuf'un ekran kartı belleği 8 GB. CARLA 0.9.16 belgesi en az 8 GB öneriyor, ama bu sürüme artık güncelleme gelmiyor. Yeni CARLA 1.0 için 16 GB önerildiği yazıyor. Bizde ikisi de denenmedi.
- Haritayı OSM'den üreten CARLA aracı hâlâ deneysel. S4 en çok zaman alacak adım olabilir.
- Hazır enkazlı şehir bulunamazsa enkazı biz ekleriz.

---

# Proje bittikten sonra
- **Sahadan geri bildirim:** Sahadaki ekip bir yolu "kapalı/açık" diye işaretler, rota hemen güncellenir. S3 aynı altyapıyı kullanır.
- **Birkaç kez görülünce kapat (yeni):** Kamyon bir yolu tek bakışta değil, birkaç kez kapalı görünce kapatsın.

# Şimdilik dışarıda (neden)

| Konu | Neden şimdilik yok |
|---|---|
| Yol yüzeyi hasarı modeli | İndirilebilir uydu yol hasarı veri seti bulunamadı (K-2). |
| Radar (SAR) görüntüsü | Erişilebilen Türkiye veri setinde tek bir radar çekimi var (K-2). |
| Drone görüntüsü | Bu proje uydu görüntüsü üzerine kurulu (K-2). |
| Çok araç, çok hedef | Önce tek aracın rotası bitmeli (K-2). |
| Dorseli tır (yeni) | Dönmesi ve geri gitmesi çok daha zor. Önce kamyon. |
| Simülasyonda trafik ve yaya (yeni) | Önce enkaz ve kapalı yol çözülmeli. |
| Gerçek araç (yeni) | Aşama C yalnız simülasyon. |

# Lisans hatırlatması
- Maxar açık verisi: CC BY-NC 4.0 (ticari kullanım yok).
- xBD: CC BY-NC-SA 4.0 (ticari kullanım yok, aynı lisansla paylaşım) (yeni).
- Copernicus EMS: ücretsiz, kaynak belirtmek zorunlu.
- OpenStreetMap: ODbL.
- CARLA: kod MIT, 3 boyutlu modeller CC-BY.

---

## Bu taslak için karar metni (KARARLAR.md'ye)

K-16 | 2026-12-23 | HEDEFLER.md üç aşamaya ayrıldı: A rota sistemi (Adım 0–8), B TEKNOFEST (T0–T4), C otonom kamyon simülasyonu (S0–S5). T0–T2 belge işleri Adım 6–8 ile aynı anda yürüyebilir. Adım 0–8'in "bitti" şartları değişmedi. | Yusuf afet yarışmasına katılmak istiyor; önceki iki yılda son başvuru Şubat sonu / Mart başıydı. Gece denetimi Adım 7 ve 8'in şartının kısmen sağlandığını gösterdi (docs/GECE_RAPORU_2026-12-23.md). | HEDEFLER.md, çalışma sırası
