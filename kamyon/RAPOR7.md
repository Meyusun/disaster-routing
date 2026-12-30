# Yedinci tur raporu: canlı sistemin son düzeltme turu

30 Aralık 2026, dal `canli`. Ölçütler koddan ve ölçümden önce yazıldı: `OLCUTLER7.md`. Bu turdan sonra sistem donduruldu; yeni özellik eklenmedi. Donmuş kod: `57dccc6`, etiket `tur7-donuk`.

**Sonuç:** Bütün ölçütler tuttu, ama **iki varış ölçütü de tam sınırda**: 7,9 m tır 14/20 (gereken 14), 5,2 m araç 16/20 (gereken 16). 40 yolculukta çarpma yok. RAPOR6'daki 9/20 sonucu olduğu gibi kalır.

## 1. Ölçütler (son sınav, bir kez, tek CARLA, kamera açık)
| # | Ölçüt | 7,9 m tır, tohum 91000–91019 | 5,2 m araç, tohum 92000–92019 | Durum |
|---|---|---|---|---|
| i | Çarpma 0 | 0 (22,7 km) | 0 (23,7 km) | **tuttu** |
| ii | Varış: tır ≥ 14/20, araç ≥ 16/20 | 14/20 | 16/20 | **tuttu, ikisi de sınırda** |
| iii | Çizilen rota = sürücünün ilk rotası, ≥ 18/20 | 20/20 | 20/20 | **tuttu** |
| iv | Görüntüde 5 sn'den uzun kesinti yok | en uzun 1,33 sn | en uzun 1,62 sn | **tuttu** |
| v | Tır giderken konan parça 0 | 0 | 0 | **tuttu** |

Kanıt: `sonuclar/tur7/surus_tir.csv`, `surus_kucuk.csv`. Sınav betiği hiç çökmedi; hiçbir yolculuk yeniden koşulmadı.

**Sayılmayan çiftler:** Kural RAPOR6'daki gibi: rota yoksa, 1.500 m'den uzunsa ya da A enkazın içindeyse aynı tohumla yeni çift çekilir. Tırda 17 çift (11 "rota uzun", 5 "rota yok", 1 "A enkazda"), küçük araçta 26 çift (15 "rota uzun", 11 "rota yok") bu yüzden elendi.

## 2. RAPOR6 ile karşılaştırma
| | Tur 6, 7,9 m tır | Tur 7, 7,9 m tır | Tur 7, 5,2 m araç |
|---|---|---|---|
| Tohum | 90000–90019 | 91000–91019 | 92000–92019 |
| Varış | 9/20 | 14/20 | 16/20 |
| Çarpma | 0 | 0 | 0 |
| Yolu tamamen kapatan enkaz varken varış | 3/11 | 5/10 | 4/6 |
| Yolu kapatan enkaz yokken varış | 6/9 | 9/10 | 12/14 |
| İnsana en yakın geçiş | 1,07 m | 0,79 m | 0,37 m |

**Bu karşılaştırma kesin değildir.** Üç sınavın tohumları, yani yolları ve engelleri farklıdır; iki aracın sınavı da birbirinin aynısı değildir. 20 yolculuk azdır: %95 aralıkla 9/20 yaklaşık %26–66, 14/20 yaklaşık %48–85, 16/20 yaklaşık %58–92 demektir. Aralıklar örtüşüyor; artışın bir kısmı şans olabilir.

**İnsana 0,37 m** (92007): araç 0,36 m/sn ile yürüme hızının çok altında, "Yolda insan var" diye dururken yürüyen insan önünden geçti. Tırdaki 0,79 m (91010) ise yatan insanın yanından 5,1 m/sn ile geçiştir; çarpma yok, ama bu hızda pay küçüktür.

## 3. Yolculuklar
### 7,9 m tır
| Tohum | Sonuç | Süre (sn) | Yol (m) | Çizilen rota (m) | Dar manevra: rota / yapılan | İlk rota aynı | Görüntüde en uzun ara (sn) | Yükleme (sn) | Engeller |
|---|---|---|---|---|---|---|---|---|---|
| 91000 | vardı | 328 | 1360 | 1363 | 1 / 1 | evet | 0.4 | 22 | yatan dar dar |
| 91001 | **varamadı:** 10 dakikalık süre doldu. | 600 | 2188 | 1084 | 4 / 3 | evet | 1.0 | 22 + 14 | yuruyen dar |
| 91002 | vardı | 230 | 609 | 613 | 3 / 4 | evet | 0.4 | 3 | dar yatan |
| 91003 | **varamadı:** Durduğu yerden dönüp çıkacak bir manevra bulamadı; durdu. | 186 | 500 | 931 | 2 / 2 | evet | 0.3 | 17 + 1 | dar kapali |
| 91004 | vardı | 319 | 743 | 556 | 3 / 5 | evet | 0.4 | 16 + 1 | yatan kapali yatan yuruyen |
| 91005 | vardı | 330 | 1171 | 1175 | 2 / 2 | evet | 0.3 | 19 | yuruyen yuruyen yatan |
| 91006 | **varamadı:** 10 dakikalık süre doldu. | 600 | 1710 | 1088 | 3 / 6 | evet | 1.3 | 22 + 28 | dar yatan kapali yuruyen |
| 91007 | vardı | 479 | 1682 | 1311 | 3 / 3 | evet | 1.0 | 15 + 2 | kapali yuruyen yatan yuruyen |
| 91008 | vardı | 341 | 1159 | 1177 | 3 / 4 | evet | 0.3 | 11 | yuruyen yuruyen |
| 91009 | vardı | 500 | 1532 | 1271 | 6 / 6 | evet | 1.0 | 21 + 3 | kapali yuruyen yatan |
| 91010 | vardı | 478 | 1932 | 1395 | 2 / 2 | evet | 1.1 | 23 + 7 | yuruyen yatan dar |
| 91011 | vardı | 299 | 1182 | 1197 | 1 / 1 | evet | 0.3 | 21 | dar yuruyen dar |
| 91012 | vardı | 306 | 874 | 874 | 3 / 3 | evet | 0.4 | 16 | dar dar dar |
| 91013 | **varamadı:** Kapalı yolu bildirdi, ama başka çıkış bulamadı; durdu. | 131 | 200 | 1097 | 1 / 3 | evet | 0.4 | 20 + 2 | kapali dar |
| 91014 | vardı | 242 | 889 | 878 | 0 / 0 | evet | 0.3 | 18 | dar yatan yatan yatan |
| 91015 | vardı | 364 | 712 | 721 | 4 / 8 | evet | 0.4 | 17 + 1 | yatan kapali |
| 91016 | vardı | 211 | 648 | 649 | 1 / 1 | evet | 0.3 | 17 | dar yuruyen yuruyen dar |
| 91017 | vardı | 458 | 1805 | 1494 | 0 / 0 | evet | 1.0 | 24 + 2 | kapali dar yatan |
| 91018 | **varamadı:** Kapalı yolu bildirdi, ama başka çıkış bulamadı; durdu. | 145 | 271 | 1476 | 2 / 2 | evet | 0.4 | 24 + 2 | yuruyen dar dar kapali |
| 91019 | **varamadı:** 10 dakikalık süre doldu. | 600 | 1535 | 1244 | 7 / 11 | evet | 0.6 | 13 + 1 | yuruyen kapali dar yuruyen |

### 5,2 m araç
| Tohum | Sonuç | Süre (sn) | Yol (m) | Çizilen rota (m) | Dar manevra: rota / yapılan | İlk rota aynı | Görüntüde en uzun ara (sn) | Yükleme (sn) | Engeller |
|---|---|---|---|---|---|---|---|---|---|
| 92000 | vardı | 138 | 582 | 589 | 0 / 0 | evet | 0.3 | 14 | dar yatan yuruyen |
| 92001 | **varamadı:** 10 dakikalık süre doldu. | 600 | 1656 | 688 | 1 / 1 | evet | 1.6 | 14 + 22 | kapali yuruyen |
| 92002 | vardı | 155 | 669 | 659 | 0 / 0 | evet | 0.3 | 11 | dar dar |
| 92003 | vardı | 204 | 1177 | 1178 | 0 / 0 | evet | 0.3 | 21 | yuruyen yuruyen yatan yuruyen |
| 92004 | **varamadı:** Kapalı yolu bildirdi, ama başka çıkış bulamadı; durdu. | 92 | 450 | 801 | 0 / 0 | evet | 0.4 | 17 | yuruyen dar yatan |
| 92005 | vardı | 153 | 700 | 704 | 0 / 0 | evet | 0.8 | 14 | yuruyen dar dar |
| 92006 | **varamadı:** Gövdesi yoldan 0,5 m'den çok taştı; sürüş kesildi. | 145 | 167 | 763 | 0 / 2 | evet | 1.2 | 16 + 4 | yuruyen yatan yatan |
| 92007 | vardı | 373 | 1037 | 918 | 0 / 2 | evet | 0.5 | 18 | yuruyen yatan dar yatan |
| 92008 | vardı | 206 | 1137 | 1144 | 0 / 0 | evet | 0.3 | 21 | dar dar yatan |
| 92009 | vardı | 334 | 1470 | 1474 | 2 / 2 | evet | 0.3 | 25 | yatan yatan yuruyen |
| 92010 | vardı | 577 | 2892 | 1329 | 0 / 0 | evet | 1.0 | 25 + 12 | dar dar yuruyen |
| 92011 | vardı | 254 | 830 | 842 | 5 / 3 | evet | 0.4 | 16 + 2 | yatan dar dar yuruyen |
| 92012 | vardı | 232 | 931 | 691 | 0 / 0 | evet | 1.0 | 16 + 2 | kapali yuruyen yuruyen yuruyen |
| 92013 | vardı | 196 | 896 | 897 | 0 / 0 | evet | 0.3 | 20 | yatan dar yatan |
| 92014 | vardı | 539 | 2316 | 898 | 0 / 0 | evet | 1.5 | 14 + 8 | dar yuruyen yatan |
| 92015 | **varamadı:** 10 dakikalık süre doldu. | 600 | 2725 | 1481 | 0 / 0 | evet | 1.4 | 10 + 10 | kapali yuruyen yuruyen |
| 92016 | vardı | 281 | 1290 | 1302 | 2 / 2 | evet | 0.3 | 22 | yuruyen dar |
| 92017 | vardı | 185 | 688 | 650 | 0 / 0 | evet | 0.5 | 17 + 1 | dar kapali yatan yatan |
| 92018 | vardı | 246 | 885 | 528 | 1 / 1 | evet | 1.0 | 12 + 3 | yuruyen kapali |
| 92019 | vardı | 255 | 1224 | 999 | 0 / 0 | evet | 1.0 | 21 + 3 | kapali yuruyen dar yuruyen |

"Yükleme" sütunu: yola çıkmadan önceki bekleme + yolda yeni rota için bekleme. Süreye sayılmaz. Engeller: "dar" yanından geçilebilen enkaz, "kapali" yolu tamamen kapatan enkaz.

### Varamayan 10 yolculuk
| Araç | Tohum | Bitiş | Ne oldu |
|---|---|---|---|
| tır | 91001 | süre doldu | 178. saniyede yanından geçilebilen enkazı (gerçek boşluk 4,5 m, tırın ölçtüğü 3,3 m) kapalı saydı; geri dönüş 2.049 m'lik ve manevralı bir yol oldu |
| tır | 91003 | yol bulamadı | Yol kapanmamıştı. Dar kavşakta dönüşü tamamlayamadı, geri çıkacak manevra bulamadı |
| tır | 91006 | süre doldu | Gerçekten kapalı yolu bildirdi; kalan yol 9 manevralı, 3.425 m |
| tır | 91013, 91018 | yol bulamadı | Gerçekten kapalı yolu bildirdi, durduğu yerden dönüp çıkamadı |
| tır | 91019 | süre doldu | Gerçekten kapalı yoldan sonra 10 manevra; süre bittiğinde B'ye kuş uçuşu 3 m vardı |
| araç | 92001 | süre doldu | 5 kez "yol kapalı" bildirdi. İlki konan kapatan enkazdı; ötekilerin gerçekten kapalı olup olmadığını ölçmedim (çevrede çok sayıda gerçek yıkık molozu var) |
| araç | 92004 | yol bulamadı | **Durduğu yerde enkaz yoktu** (ilk enkaz yaklaşık 80 m ilerideydi). Harita ile bina verisi burada çakışıyor: bina 7–10 m'lik yola giriyor, yaklaşık 4 m boşluk kalıyor. Araç bunu kapalı saydı, dönemedi |
| araç | 92006 | yoldan taştı | Gerçek moloz ile yatan insanın arasında kaldı; geri dönüş manevrasında gövdesi 0,5 m taştı, hakem sürüşü kesti |
| araç | 92015 | süre doldu | Gerçekten kapalı yoldan sonra 2.070 m'lik yeni rota; süre bittiğinde B'ye kuş uçuşu 143 m kalmıştı |

Enkaz ve bina yerleri, sınavdan sonra aynı A, B ve tohumla rota yeniden hesaplanarak bulundu (sürüş yeniden koşulmadı). Aracın o anki yeri kalan metreden hesaplandığı için birkaç metre yaklaşıktır.

**Varanlarda da gereksiz dönüş var:** 92010, yanından geçilebilen enkazı (4,15 m boşluk, ölçtüğü 2,5 m) kapalı sayıp 1.329 m yerine 2.892 m gitti ve 577. saniyede vardı. 92014 de kapatan enkaz yokken yolu kapalı bildirdi ve 898 m yerine 2.316 m gitti; orada yolun ortasında yatan insan vardı, yanından geçecek yer olup olmadığını ölçmedim.

**Kalan asıl zayıflık** RAPOR6'dakiyle aynı türden: tır yol kapanınca dar sokakta dönemiyor. Yolu tamamen kapatan enkaz olan 10 yolculuğun 5'inde vardı; varamadığı 5'in 4'ünde kapanan yola ulaşmıştı (91003 oraya varmadan takıldı).

## 4. Ne düzeltildi
| # | Sorun | Neden | Düzeltme |
|---|---|---|---|
| 1 | 3B görüntü sürüşün ortasında kayboluyordu | Sayfaya giden akışta kareleri ayıran işaret 3 bayttı ve resmin içinde de rastgele çıkıyordu (400 karenin 4'ünde). Tarayıcı kareyi oradan bölüp resmi kalıcı bırakıyordu; gerçek karelerle yeniden üretildi | Akış kaldırıldı, sayfa kareleri tek tek ister. Kesilirse kendiliğinden döner; dönmezse kutuda gerçek neden yazar. Kamera susarsa yeniden açılır |
| 2 | Çevre sürerken yükleniyordu | Yükleme yalnız tırın çevresini kapsıyordu. Ayrıca CARLA düşük kalitede yaklaşık 100 m'den uzağı çizmiyordu: yüklü bina bile sonradan beliriyordu | Rotanın tamamının 250 m çevresi yola çıkmadan yüklenir, yolculuk bitene kadar silinmez; çizim uzaklığı artırıldı. Yeni rotada tır frende bekler, sürücünün saati durur |
| 3 | Çizilen rota ile sürülen farklıydı | Sayfa ile tır ayrı yöntemle plan yapıyordu | Sayfa rotayı tırın A'daki pozundan sürücünün kendi planlayıcısıyla (`ilk_plan`) hesaplar; tır da önce çizilen bu rotayı dener, sığmazsa serbest planlar. Fark olursa sayfa "Tır rotayı değiştirdi: neden" yazar |
| 4 | Dar kavşaklarda takılma | Sürücü manevrasız yolu ne kadar uzun olursa olsun seçiyor, bulamazsa manevrayı yalnız 80 m sayıyordu; ayrıca sürücüde manevradan sonra takılmanın üç nedeni vardı | Her ileri-geri manevra 200 m ek yol sayılır; üç neden giderildi. Sorun başına 3 deneme hakkı burada doldu |
| 5 | A'dayken takılma | Sürücü ilk planı bulamıyordu | A aynı yolda en çok 3 kez kaydırılır, kaç metre kaydığı yazar |

**Ölçüt iii nasıl okunmalı:** tır çizilen rotayı önce denediği için 20/20, birbirinden bağımsız iki planın uyuşması değildir. Çizilen rotanın o pozdan gerçekten sürülebildiğini gösterir.

**A kaydırma hiç denk gelmedi:** ne CARLA geliştirme koşularında ne sınavda bir kez bile gerekti (`a_kayma_m` hep 0). Yalnız birim testleriyle denendi.

**Manevra cezasının seçimi.** Hafif benzetimde (CARLA değil), tohum 0–59 tırla ve 0–29 küçük araçla, aday başına 90 yolculuk. Kural, seçimde kullanılan koşudan önce yazıldı: en çok varış; fark 2 ya da daha azsa küçük ceza.

| Ceza (m) | Tır, 60'ta | Araç, 30'da | Toplam |
|---|---|---|---|
| 80 (sürücüde önceden kullanılan değer) | 38 | 24 | 62 |
| **200 (seçilen)** | 41 | 23 | 64 |
| 400 | 43 | 22 | 65 |
| 700 | 42 | 22 | 64 |
| 1200 | 39 | 22 | 61 |

Farklar küçüktür: ceza tek başına varışı belirgin artırmıyor. 80 m satırı da yeni sürücüyle koşuldu; eski sürücünün sonucu değildir.

Seçimin geçmişi: sürücüdeki takılma nedenleri düzeltildikçe koşu üç kez baştan başlatıldı (156, 83 ve 83 yolculukta), yarım kalan sonuçlar kullanılmadı. Kapsam süre yüzünden 0–99'dan bu tohumlara indirildi. Kural git'e ilk iki yarım koşudan sonra, seçimde kullanılan koşudan önce girdi. Benzetimin engelleri arasında bilinen gerçek moloz ve 3B bina yerleri de vardır; rota bunları görmez, sisteme yalnız 200 sayısı geçer. Dosyalar: `sonuclar/tur7/ceza_secimi_tir.csv`, `ceza_secimi_kucuk.csv` (yalnız yerel depoda; ortak repoya sınav CSV'leri gider).

**Geliştirmede bulunan iki güvenlik hatası** (ikisi de sınavdan önce düzeltildi):
- **Küçük araç yatan insana çarptı** (tohum 30). Tavandaki tek lidar burnun önünü görmüyordu. Büyük tırdaki iki lidarlı yerleşim küçük araca da uygulandı; artık yaklaşık 20 m'den görüyor. Bu, küçük aracın algılayıcı yerleşimini değiştirir; model ve eşikler aynıdır.
- **Boş yolu kapalı sanma** (tohum 30, 32, 36, 66). Aracın kendi burnu ve yol düzeyinin kayması engel gibi görünüyordu. Yolun yüksekliği artık ilk 10 taramada ölçülüp sabit tutuluyor. 36 ve 66 son kodla CARLA'da vardı; 32 yalnız birim testiyle denendi, CARLA'da yeniden koşulmadı. Bu, sahnenin düz olmasına dayanır; yokuşta yeniden düşünülmelidir.

**Ekran kartı belleği:** en uzun geliştirme rotasında (1.514 m) 5,9 GB ölçüldü, 8 GB'a sığdı. Doku küçültülmedi, mesafe 250 m kaldı.

## 5. Sınırlar
- Varış ölçütleri sınırda tuttu; başka 20 yolculukta altında kalabilir. Son kodla geliştirme denemelerinde tır 4'te 2 (66–69), küçük araç 7'de 7 (35–41) vardı. Bir önceki sürümde varamayan 32, 33 ve 34 son kodla yeniden denenmedi.
- Görüntü kesintisi (iv) sürücü sürecinin sayfaya gönderdiği karelerden ölçüldü; sınavda tarayıcı açık değildi. Sayfanın kendisi iki kayıtta izlendi.
- **3B gerçeğe bakan iki yer:** A enkazın içindeyse yolculuk başlamaz (sınavda 1 çift) ve A kaydırılırken enkazlı yer atlanır. Rotaya enkazın yeri geçmez, yalnız yeni A geçer.
- Yükleme beklemesi (yola çıkmadan önce ortanca 16–18, en uzun 25 sn) ve sürücünün plan araması süreye sayılmaz. **Plan araması tek seferde en çok 190 sn sürdü** (tır, gerçek zamanla); o sırada benzetim saati durur. Gerçek araçta bu süre yolda geçerdi.
- Yol genişlikleri OpenStreetMap türünden varsayılır; bazı yerlerde bina yola girer (92004).
- RAPOR6'daki sınırlar geçerlidir: model yanılır, 3B enkazın yayılması varsayımdır, zemin düzdür, trafik yoktur. Bu bir benzetimdir; sahada denenmedi.

## 6. Kayıtlar
Tıklamadan varışa, 1920×1080, geliştirme tohumu 62, donmuş kod: 1.160 m, 313,7 sn, çarpma 0. **Seçilmiş başarılı bir yolculuktur**; varış oranı yukarıdaki tablodadır.
- `videolar/canli_deneme2.mp4` (6 dk 8 sn): kesilmemiş.
- `videolar/canli_sunum.mp4` (5 dk 32 sn): 2 yerde toplam 36 sn bekleme kesildi, köşede "bekleme kesildi" yazar. Hızlandırılan yer yok.

İkisini de baştan sona 5 saniyede bir kareyle izledim: sürüşte boş 3B kutusu, beliren bina yok; sunumda yükleme ekranı yok.

## 7. Testler
```
$ ./py -m pytest -q
162 passed
$ canli/py -m pytest -q canli/tests
92 passed
```
`beyin/`, `sim_hafif/`, `ortak/`, `yaya_sinavi/` ve `sim_carla/` bu turda değişmedi (`git diff ceda785` boş). `dr/` bu depoda izlenmez; ortak repodaki `origin/yaya-sinavi` sürümüyle birebir aynıdır (`routing.py` dahil).

Ortak repodan temiz klonda da koşuldu: canlı testler 92 geçti, ana testler 159 geçti, 3 atlandı. Klona veri, ortam ve `hazir_kod/` dışarıdan bağlandı; bunlar ortak repoda yoktur (`canli/KULLANIM.md`).

## 8. Bağımsız denetim
Ayrı bir alt ajan salt okunur çalıştı ve sayıları CSV'lerden yeniden hesapladı.

| Soru | Hüküm |
|---|---|
| Rapordaki sayılar dosyalarla aynı mı? | **Tablolar aynı.** Metinde bir yanlış sayı (91019'da 11 yerine 10 manevra), bir yanlış anlatım (tırın ilk planı) ve bir geçersiz kanıt (`dr/`) buldu; bunlar ve eksik bulduğu açıklamalar yukarıda düzeltildi |
| Yeni rota maliyeti hasar ya da 3B gerçek bilgisi kullanıyor mu? | **Hayır.** Maliyet: uzunluk + canlı modelin belirsiz yol cezası + dar kavşak başına 200 m. Dar kavşak listesi yalnız harita ve araç boyutundan gelir |
| Sınav donmuş kodla bir kez mi koşuldu? | **Evet** (bütün satırlarda `57dccc6`) |

Denetçinin açık bıraktığı: A kaydırma iletisinin 3B bilgi sızdırmadığını sınayan bir test yok; kod okunarak denetlendi.
