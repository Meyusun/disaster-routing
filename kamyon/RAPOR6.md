# Altıncı tur raporu: canlı deprem rota sistemi

29 Aralık 2026, dal `canli` (push yok). Ölçütler ölçümden önce yazıldı: `OLCUTLER6.md`. Keşif ölçümleri: `KESIF6.md`. Kullanım: `canli/KULLANIM.md`.

**Ne yapıyor:** Sayfada uydu haritasında A ve B'ye tıklanır. Hasar modeli o anda Maxar görüntüsünü kare kare tarar, yıkık işaretlerinden kapanan yolları (S7) çıkarır, tırın dönebildiği yollardan rota çizer. Tır aynı şehrin CARLA'daki kopyasında A'dan B'ye T5 sürücüsüyle kendi gider; harita, 3B görüntü ve olaylar aynı sayfada canlı izlenir.

**Ne değil:** Bu bir benzetimdir, sahada denenmedi. Model işaretleri kesin değildir.

## 1. Ölçütler
| # | Ölçüt | Sonuç | Durum | Kanıt |
|---|---|---|---|---|
| 0c | Model denetimi: 85 işaret, en çok 2 fark | 85 işaret (69 kapat, 16 belirsiz), 0 fark; ikinci kurulumda | **tuttu** | `KESIF6.md` c, `canli/denetim_model.py` |
| i | Tıklamadan rotaya ≤ 60 sn, 20'nin en az 18'i | 20/20; en uzun 8,9 sn, ortanca 4,9 sn (ayrıca 13 çift "rota yok") | **tuttu** | `sonuclar/tur6/asama1_sure.csv` |
| ii | 2022 işaretleri ≤ 0,5 × sonrası, ortak alanda | 31 / 305 = 0,10 (ortak 12.918 bina) | **tuttu** | `sonuclar/tur6/asama1_once_sonra.csv` |
| iii | 1. kuralın testi | hasar dosyalarının hiç olmadığı kopyada aynı işaret, aynı kapalı yollar, aynı rota (test denetimden sonra güçlendirildi, bkz. 7) | **tuttu** | `canli/tests/test_hazir_yok.py` |
| iv | Harita – CARLA yer hatası: medyan ≤ 2, en büyük ≤ 3 m | OSM çizgisine karşılık gelen şeride göre: medyan 0,00, en büyük 1,49 m. **Yol yüzeyinin ortasına göre: medyan 0,00, en büyük 5,00 m** (20 noktanın 1'i) | **şeride göre tuttu, yüzey ortasına göre tutmadı** | `sonuclar/tur6/hiza.csv` |
| v | 3B enkaz modelden konmaz, rota 3B gerçeği okumaz | içe aktarma ve dosya testleri | **tuttu** | `canli/tests/test_ayrim.py` |
| vi | Engeller tohumla tekrarlanır, elle ekle/sil, engelsiz | testli | **tuttu** | `canli/tests/test_gercek.py`, `test_sunucu.py` |
| vii | Son sınavda çarpma 0 | 20 yolculuk, 20,6 km, çarpma 0; insana en yakın geçiş 1,07 m | **tuttu** | `sonuclar/tur6/surus_sinav.csv` |
| viii | Son sınavda varış ≥ 14/20 | **9/20** | **TUTMADI** | aynı dosya |

**iv için not:** İlk yazdığım ölçü yolun yüzey ortasına bakıyordu ve bir noktada 5,0 m verdi. Orada harita çevirici tek yönlü bir bağlantı yoluna sağdan üç ek şerit koymuş; ana şerit OSM çizgisinin üstünde. İkinci ölçüyü bu sonucu gördükten sonra ekledim, aynı 20 noktada ikisini de veriyorum.

## 2. Son sınav: 20 yolculuk (tohum 90000–90019)
Kod sınavdan önce donduruldu (`9d4c4fd`, etiket `tur6-donuk`) ve sınav bir kez koşuldu. A-B kuralı önceden yazılıydı: kuş uçuşu 300–1000 m, rota en çok 1500 m; A enkazın içindeyse çift elenir (sınavda 0 kez oldu; seçimin 3B gerçeğe baktığı tek yer budur). 18 çift bu yüzden ayrı sayıldı (12 "rota uzun", 6 "rota yok"); aynı tohumla yeni çift çekildi. Açılışta bellek dolduğu için ikinci CARLA sunucusu kapandı ve yeniden açıldı; o sırada hiçbir yolculuk başlamamıştı.

| Tohum | Sonuç | Süre (sn) | Yol (m) | Çizilen rota (m) | Engeller | Bildirim | İnsana en yakın (m) |
|---|---|---|---|---|---|---|---|
| 90000 | vardı | 342,8 | 1040 | 934 | geçilir enkaz, geçilir enkaz, geçilir enkaz, kapatan enkaz | 0 | – |
| 90001 | **varamadı:** Bildiği bütün yollar kapandı; durdu | 575,6 | 1399 | 941 | yatan, geçilir enkaz, kapatan enkaz, yatan | 2 | 1,19 |
| 90002 | vardı | 511,2 | 1539 | 1237 | yürüyen, geçilir enkaz | 0 | 1,57 |
| 90003 | **varamadı:** Bildiği bütün yollar kapandı; durdu | 130,0 | 311 | 1304 | kapatan enkaz, geçilir enkaz | 0 | – |
| 90004 | **varamadı:** 10 dakikalık süre doldu | 600,1 | 1862 | 1473 | kapatan enkaz, yatan, yürüyen | 1 | 1,54 |
| 90005 | vardı | 438,2 | 1741 | 1494 | yürüyen, geçilir enkaz, yürüyen, kapatan enkaz | 1 | 1,42 |
| 90006 | **varamadı:** Bildiği bütün yollar kapandı; durdu | 1,4 | 0 | 1150 | kapatan enkaz, yürüyen, yürüyen | 0 | – |
| 90007 | **varamadı:** Gövdesi yoldan 0,5 m'den çok taştı; sürüş kesildi | 535,0 | 1486 | 1100 | geçilir enkaz, kapatan enkaz, yürüyen | 0 | – |
| 90008 | **varamadı:** Takıldı; durdu | 147,6 | 175 | 915 | yürüyen, geçilir enkaz | 0 | – |
| 90009 | vardı | 338,3 | 1225 | 1248 | yürüyen, geçilir enkaz | 0 | 1,33 |
| 90010 | **varamadı:** 10 dakikalık süre doldu | 600,1 | 1198 | 479 | geçilir enkaz, geçilir enkaz, kapatan enkaz, geçilir enkaz | 1 | – |
| 90011 | vardı | 276,6 | 1047 | 1056 | yatan, yürüyen | 0 | 1,41 |
| 90012 | vardı | 191,6 | 657 | 665 | geçilir enkaz, geçilir enkaz | 0 | – |
| 90013 | vardı | 283,7 | 933 | 746 | kapatan enkaz, yürüyen, yürüyen, yürüyen | 1 | 1,61 |
| 90014 | **varamadı:** Bildiği bütün yollar kapandı; durdu | 312,2 | 842 | 986 | yürüyen, yatan, geçilir enkaz | 0 | 2,8 |
| 90015 | **varamadı:** Bildiği bütün yollar kapandı; durdu | 80,0 | 300 | 1413 | yatan, yatan | 1 | 7,99 |
| 90016 | vardı | 312,8 | 1366 | 1369 | geçilir enkaz, yürüyen, yürüyen | 0 | 1,41 |
| 90017 | **varamadı:** 10 dakikalık süre doldu | 600,1 | 1306 | 1218 | kapatan enkaz, yatan, geçilir enkaz | 1 | – |
| 90018 | vardı | 279,8 | 1104 | 987 | geçilir enkaz, yürüyen, geçilir enkaz, yürüyen | 0 | 1,36 |
| 90019 | **varamadı:** Bildiği bütün yollar kapandı; durdu | 339,0 | 1082 | 1037 | kapatan enkaz, yatan, yatan | 1 | 1,07 |

### Varamayan 11 yolculuk
| Neden | Tohumlar | Ne oldu |
|---|---|---|
| Kapalı yol bildirildi, başka çıkış bulunamadı | 90001, 90015, 90019 | Tır yolu bildirdi, durduğu yerden dönüp çıkacak manevra bulamadı. 90015'te dar sokağı yatan insan kapatıyordu; tır yanından geçmedi, bildirdi |
| Yol kapanmadan çıkış manevrası bulunamadı | 90003, 90006, 90014 | Bildirim yok. Tır dar kavşakta döneceği manevrayı bulamadı. 90006 daha A'dayken durdu; çıkış önceden binasız denetlenmişti, neden 3B'deki binalar olabilir (kesin değil) |
| 10 dakika doldu | 90004, 90010, 90017 | 90004: süre art arda manevralarda geçti, kapalı yol ancak 584. saniyede bildirildi. 90010: 54. saniyedeki bildirimden sonra uzun manevra zinciri. 90017: ayrıca 355–428. saniyeler arasında bakıp geri çekilme döngüsü |
| Gövde yoldan 0,5 m'den çok taştı | 90007 | 535. saniyede, manevrada; hakem sürüşü kesti |
| Takıldı | 90008 | Manevrada son an freni; 90 saniye ilerleyemeyince durdu |

Yolu tamamen kapatan enkaz olan 11 yolculuğun 3'ü, olmayan 9'unun 6'sı vardı. Ortak nokta **dar kavşak manevraları**: 11 yolculuğun hepsinde tır manevra yapıyor ya da manevra arıyordu. Haritada bu tırın tek hamlede dönebildiği yol yalnız %6,8. Algının payını ayırmadım: 90008 ve 90017'de gereksiz fren ya da bekleme de olabilir. Tablodaki "bildiği bütün yollar kapandı" sözü sınav günkü program metnidir; bildirimi 0 olanlarda yol kapanmamıştı.

Geliştirmede (tohum 0–99) sınavdan önceki son sürümlerde 20, 21, 31, 32, 33 vardı, 34 taştı; son sarkma ayarından sonra yalnız 40 sonuna kadar koşuldu ve vardı. Sayı az, ayar da bu tohumlara bakarak yapıldı; doğru sayı sınavınkidir.

## 3. Nasıl çalışıyor
| Parça | Dosya | Not |
|---|---|---|
| Uydu, bina, yol indirme | `canli/indir.py`, `yolagi.py` | hasar bilgisi inmez |
| Kayma (modelsiz) | `canli/kayma.py` | `dr/kayma.py` yöntemi |
| Canlı model | `canli/model.py` | `temiz_seed1`, T = 0,60, 3 m pay; bina ancak onu örten bütün kareler taranınca kesinleşir |
| Tarama + S7 + rota | `canli/rota.py` | `dr/model_isaret.py`, `beyin/rota.py` içe aktarılır |
| Aracın girebildiği yollar | `canli/erisim.py` | sürücünün kendi manevra aramasıyla, önceden hesaplanır (hasardan bağımsız) |
| Sayfa ve sunucu | `canli/sunucu.py`, `sayfa.html` | yalnız 127.0.0.1 |
| 3B gerçek (enkaz, engel) | `canli/gercek.py` | yalnız sürücü sürecinde |
| Akan 3B sahne | `canli/sahne.py` | tırın 250 m çevresi yüklenir |
| Sürücü süreci | `canli/surus.py` | T5, `beyin/` değişmedi |

**Hazır hasar neden okunamıyor:** Rota tarafı ayrı süreçtedir ve `gercek.py`'yi içe aktarmaz. `canli/tests/test_hazir_yok.py` sistemi, yasak dosyaların hiç bulunmadığı bir proje kopyasında çalıştırır: işaretler, kapanan yollar ve rota birebir aynı çıkar.

## 4. Yolda bulunan ve düzeltilen hatalar
Hepsi geliştirme tohumlarında (0–99) görüldü, sınavdan önce düzeltildi. `beyin/`, `sim_hafif/`, `ortak/`, `yaya_sinavi/` ve `veri/afet-rota` kodu değişmedi; düzeltmeler `canli/` içindedir.

| Belirti | Neden | Düzeltme |
|---|---|---|
| Model denetimi 85 yerine 88 işaret | pip'teki GDAL, JPEG renk kanalını başka çözüyor | ham karo + OpenCV (`indir.py`) |
| Tır sürerken konumu kayıyor | sahne yüklenirken dünya fazladan ilerletiliyordu | yükleme dünyayı ilerletmiyor (`sahne.py`, testli) |
| Sürücü dakikalarca düşünüyor | 29 bin parçalı ağda her soruda baştan arama | aynı cevabı veren hızlı servis (`hizli_rota.py`, eşitlik testli) |
| Boş kavşakta "yol kapalı" | harita çevirici, kaldırımı sürüş şeridinin üstüne koymuş | taşan kaldırım CARLA haritasında kesildi (`yolagi.xodr_carla`, testli) |
| Boş T kavşağında "yol kapalı" | lidar ön işlemesinin yol düzlemi eğiliyor | yükseklik yol düzeyinden de denetleniyor (`carla_sim.py`, testli) |
| Yatan insanın 0,1 m yanından geçiş | insan yanlışlıkla 1,8 m havaya konmuştu | zemin, insan konmadan ölçülüyor (testli) |
| Dokunmadan "çarptı" | hakem, moloz küplerine değil çizim çerçevesine bakıyordu | küplerin gerçek taban izi (testli) |
| Manevrada yoldan taşma | sürücünün sarkma izni 0,6 m, hakem sınırı 0,5 m | izin 0,15–0,3 m, tekerler yolun içinde (`surucu.py`) |
| Uzun blokta "açık yol yok" | dar kavşaklı çıkış yalnız 45 m geride aranıyordu | 250 m'ye kadar (`surucu.py`) |

**Sınavdan SONRA bulunan hata (tarama).** Tarama sırasına göre 1–3 bina hiç değerlendirilmeden kalabiliyordu: 305 işaret yerine 302–304. Tekrarlanabilirlik ölçümü yakaladı; `canli/model.py` düzeltildi, artık her sırada aynı 245 yıkık + 60 belki çıkıyor (testli; eski koddaki oynamanın çıktısı saklanmadı). **Son sınav bu hatayla koşuldu**; sınavın karne sütunlarındaki 57–61 / 34 / 58–62 oynaması bundandır. Sınav bir kez koşulacağı için tekrarlanmadı. Model denetimi, önce/sonra ölçümü ve süre ölçümü düzeltilmiş kodla yenilendi. Sınavdan sonra ayrıca yalnız sayfa düzeni değişti (olay listesi sürüşte görünür, sayfa süren sürüşe katılır).

**Sürücü T5 mi?** Algı, fren, yaya ve geçiş kuralları T5'in kendisidir. `canli/surucu.py` yalnız iki yöntemi değiştirir: manevra sarkma payı (daha sıkı) ve geri arama mesafesi (daha uzun). `canli/carla_sim.py` CARLA lidar ön işlemesinin bir adımını değiştirir.

## 5. Sınırlar
- **Model yanılır.** Bilinen 1 km'lik karede, aynı S7 kuralıyla: gerçek listeye göre kapalı 119 yolun 62'sini model de kapattı, 57'sini kaçırdı; 34 yolu boşuna kapattı. Gerçek liste yalnız o kareyi kapsar.
- **İşaretler eşik çevresinde kırılgan.** Gözle görülmeyen bir JPEG renk farkı 85 işaretin 7'sini değiştirdi (KESIF6.md, c).
- **3B enkazın yayılması varsayımdır:** gerçek yıkık bina her yöne 9,4 m (S7'deki değer).
- **Yol genişliği, kaldırım ve bina görünüşü gerçek değildir.** Şerit genişlikleri OSM türünden varsayılır, zemin düzdür (eğim yok), park etmiş araç ve trafik yoktur.
- Tırın girebildiği yol oranı (%80) bu varsayılan genişliklere göredir ve neredeyse her kavşakta manevra ister; gerçekte daha düşük olabilir.
- Alçak engel düzeltmesi (`canli/carla_sim.py`) düz zemine dayanır; yokuşlu sahnede yeniden düşünülmelidir.
- **Çizilen rota ile tırın ilk rotası farklı olabilir.** Sürücü yola çıkarken yolu gerçek pozundan yeniden planlar; birkaç santimlik fark bir dönüşü eleyebilir (deneme videosunda çizilen 746 m, sürücünün seçtiği 1.872 m). Sayfa o an yeni rotayı çizer.
- Sürücü yeni yol ararken benzetim saati durur; sayfa bunu "Tır yolunu planlıyor" diye yazar. Gerçek araçta bu süre yolda geçerdi.
- CARLA sunucusu 2000–2002 kapılarını bütün ağ arayüzlerinde açar (kendi davranışı). Sayfa yalnız 127.0.0.1'dedir.
- Uydu görüntüsü Maxar Open Data, CC BY-NC 4.0 (ticari kullanılamaz).
- Bu bir benzetimdir; sahada denenmedi.

## 6. Testler ve teslim
```
$ ./py -m pytest -q
162 passed, 78 warnings in 123.26s
$ canli/py -m pytest -q canli/tests
56 passed in 48.70s
```
- `bash canli/baslat.sh`: sunucu, CARLA ve tarayıcıyı açar; Ctrl+C hepsini kapatır (denendi: kapanınca süreç kalmıyor).
- `videolar/canli_deneme.mp4` (7 dk 59 sn): tıklama, tarama, rota, engellerin yanından geçiş, insanı bekleme, varış (1.873 m, 428 sn, çarpma 0). Geliştirme tohumu 21, son kod. **Seçilmiş başarılı bir yolculuktur**; sınavdaki varış oranı 9/20'dir.
- `videolar/canli_asama1_1.png`, `_2.png`, `_3.png`: Aşama 1 sayfasının ekran görüntüleri.

## 7. Bağımsız denetim
Ayrı bir alt ajan salt okunur çalıştı; proje dosyalarını kendisi izledi (`strace`) ve sistemi hasar dosyalarının boşaltıldığı bir alanda yeniden koştu.

| Soru | Hüküm |
|---|---|
| Hazır hasar okunuyor mu? | **Sistem temiz.** Testim zayıftı: seçtiğim A-B'de rota çıkmıyordu, "aynı rota" boş cevapla geçiyordu. Test düzeltildi: rotası olan istek, gerçek kod kopyası, 121 karenin tamamı |
| 3B gerçek rota tarafına sızıyor mu? | **Temiz** |
| Rapordaki sayılar dosyalarla aynı mı? | **Sınav tablosu aynı.** Başarısızlık nedenleri, geliştirme oranı ve bellek sayısındaki yanlış ya da yanıltıcı cümleler düzeltildi |

**Kendi kuralımı bir kez çiğnedim:** ilk deneme videosunu 90013 tohumuyla çekmiştim; o tohumlar yalnız sınav içindi. Sınav sonucunu etkilemedi (sınavdan sonraydı). Video geliştirme tohumuyla yeniden çekildi.
