"""Surucu sureci: CARLA + 3B dunya (gercek) + T5 surucu. Sunucudan AYRI surec; aradaki tek bag bir boru (Pipe).

Sunucudan gelen: A, B, arac, kapali/belirsiz yollar, rota cizgisi, engel istekleri, kamera, dur.
Sunucuya giden: engellerin SAYFADA gosterilecek yeri, durum, olay, kare, karne. Sunucunun rota kodu bunlari okumaz, yalniz sayfaya iletir.
"""
import json
import math
import os
import queue
import subprocess
import sys
import threading
import time

import pyproj  # noqa: F401
import numpy as np

from canli import alan as A

PORT = int(os.environ.get("CANLI_CARLA_PORT", 2000))
SURE = 600.0                                                # yolculuk en cok 10 dakika (benzetim saati; yukleme beklemesi haric)
OTURMA = 25                                                 # yuklemeden sonra goruntunun oturmasi icin beklenen dunya adimi
KAYDIR, KAYDIR_EN_COK = (10.0, -10.0, 20.0, -20.0, 30.0, -30.0, 6.0, -6.0), 3      # A'dan cikilamazsa ayni yolda denenecek kaymalar (m); en cok 3'u denenir
KARE_BOY = (1280, 720)
KAMERA = {"arka": 78, "kus": 62, "on": 90}                  # gorus acisi (derece)
OLAY = {"engel": "Engel gördü, yavaşlıyor", "gecis": "Engelin yanından geçiyor", "bak": "Durdu, bakıyor", "kapali_bildirildi": "Yol kapalı, bildirdi", "geri": "Geri çıkıyor", "yeni_rota": "Yeni rota aldı", "manevra": "İleri-geri manevra yapıyor",
        "dar_kavsak": "Dar kavşak: manevrayla dönecek", "manevrayla_don": "Manevrayla dönüyor", "insan": "Yolda insan var, bekliyor", "arac": "Yolda hareketli cisim var, bekliyor", "yol_bosaldi": "Yol boşaldı, devam ediyor",
        "insan_olabilir": "Yerde yatan insan olabilir, çok yavaş geçiyor", "son_an_freni": "Son an freni", "BITTI": "Hedefe vardı", "YOL_YOK": "Açık yol kalmadı, durdu", "TAKILDI": "Takıldı, durdu", "acik_yol_yok": "Açık yol bulunamadı",
        "ilerleyemiyor": "İlerleyemiyor, durdu", "lidar_yok": "Sensör verisi kesildi", "lidar_geldi": "Sensör geri geldi", "biraz_geri": "Biraz geri çekiliyor"}
ONEMLI = {"kapali_bildirildi", "YOL_YOK", "TAKILDI", "ilerleyemiyor", "son_an_freni", "acik_yol_yok"}


class Durdu(Exception):
    pass


def derece(xy):
    lo, la = A.cevir(A.IZDUSUM, "EPSG:4326").transform(*np.asarray(xy, float).reshape(-1, 2).T)
    return np.round(np.c_[la, lo], 7).tolist()


# ---------------------------------------------------------------- CARLA sunucusu
class CarlaSunucu:
    """CARLA'yi acar; yalniz KENDI actigi sureci kapatir."""

    def __init__(self, acildi=lambda pid: None):
        self.pid, self.acildi = None, acildi                 # acildi(pid): sunucu sureci de bilsin; acilisin ortasinda kapatilirsa CARLA'yi o kapatir

    def _pid(self):
        r = subprocess.run(["pgrep", "-u", str(os.getuid()), "-f", "CarlaUE4-Linux-Shipping.*-carla-rpc-port=%d" % PORT], capture_output=True, text=True).stdout.split()
        return int(r[0]) if r else None

    def _artik_temizle(self):
        """Cokmus bir CARLA'dan sahipsiz kalan RecastBuilder portu tutar ve yeni CARLA acilamaz. Yalniz BIZIM portumuzu dinleyen ve ust sureci olmus olan kapatilir."""
        import re
        import signal
        o = subprocess.run(["ss", "-ltnpH", "sport = :%d" % PORT], capture_output=True, text=True).stdout
        for q in set(re.findall(r'"RecastBuilder",pid=(\d+)', o)):
            try:
                ust = int(open("/proc/%s/stat" % q).read().rsplit(")", 1)[1].split()[1])
                if "CarlaUE4" not in open("/proc/%d/cmdline" % ust).read():
                    os.kill(int(q), signal.SIGKILL)
                    time.sleep(0.5)
            except (OSError, ValueError):
                pass

    def ac(self):
        from sim_carla import sim as S
        if self._pid() is None:
            self._artik_temizle()
            env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
            subprocess.run(["bash", os.path.join(A.KOK, "sim_carla", "baslat.sh"), str(PORT)], cwd=A.KOK, env=env, stdout=subprocess.DEVNULL, check=True)
            for _ in range(60):                             # surec adi birkac saniye sonra gorunur
                self.pid = self._pid()
                if self.pid:
                    break
                time.sleep(0.5)
            if self.pid is None:
                raise RuntimeError("CARLA başlamadan kapandı (logs/carla.log)")
            self.acildi(self.pid)
        for _ in range(60):                                 # acilirken yapilan ilk baglanti takilabiliyor: her denemede yeni istemci
            try:
                c = S.baglan(PORT, 4.0)
                c.get_server_version()
                c.set_timeout(60)
                return c
            except RuntimeError:
                if self._pid() is None:
                    raise RuntimeError("CARLA açılırken kapandı (logs/carla.log)")
                time.sleep(1.0)
        raise RuntimeError("CARLA açılmadı (logs/carla.log)")

    def yardimci_kapat(self):
        """CARLA, OpenDRIVE dunyasi kurulunca yaya yollarini hesaplayan RecastBuilder'i baslatir: 3 km'lik haritada 20 dakikada bitmedi ve
        CARLA kapaninca portu tutuyor. Insanlari dogrudan surdugumuz icin gerekmez. Yalniz KENDI CARLA'mizin cocugu kapatilir."""
        import signal
        p = self._pid()
        for q in subprocess.run(["pgrep", "-P", str(p), "-f", "RecastBuilder"], capture_output=True, text=True).stdout.split() if p else ():
            os.kill(int(q), signal.SIGKILL)

    def kapat(self):
        import signal
        if self.pid:
            self.yardimci_kapat()
            for s, bekle in ((signal.SIGTERM, 6), (signal.SIGKILL, 2)):
                try:
                    os.kill(self.pid, s)
                except ProcessLookupError:
                    break
                for _ in range(bekle * 5):
                    if self._pid() != self.pid:
                        break
                    time.sleep(0.2)
            self.pid = None


class YakinListe(list):
    """Hakemin engel listesi: uzerinde donulurken yalniz tirin 30 m yakinindakiler gezilir (3 km'de 2000'den cok moloz izi var; hepsine bakmak her adimda 17 ms).
    Uzaktakiler carpma ve en yakin uzaklik icin onemsizdir; yakinda hic yoksa en yakini verilir."""

    def __init__(self, L, yer):
        super().__init__(L)
        from scipy.spatial import cKDTree
        self.yer, self.r = yer, np.array([g.hausdorff_distance(g.centroid) for g in L] or [0.0])
        self.t = cKDTree([g.centroid.coords[0] for g in L]) if L else None

    def __iter__(self):
        if self.t is None:
            return iter(())
        k = self.t.query_ball_point(self.yer(), 30.0 + float(self.r.max()))
        return (self[i] for i in (k or [int(self.t.query(self.yer())[1])]))


# ---------------------------------------------------------------- insanlar
class Insanlar:
    """Yuruyen ve yatan insanlar + hakem: govde-insan uzakligi her adimda. Kan, yara yok (CARLA'nin duz yaya modelleri)."""

    def __init__(self, w, L):
        import carla
        from shapely.geometry import Polygon
        self.w, self.carla, self.bl = w, carla, w.get_blueprint_library()
        self.K, self.A, self.en, self.en_an, self.carpti = [], [], 99.0, None, None
        kisi = sorted(b.id for b in self.bl.filter("walker.pedestrian.*"))
        for d in L:
            x, y, a = d["yer"]
            p, u, n = np.array([x, y]), np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])
            ad = kisi[d["kisi"] % len(kisi)]
            if d["tur"] == "yuruyen":
                sag, sol = d["aralik"]
                e0, e1 = (sag - 1.0, sol + 1.2) if d["yan"] < 0 else (sol + 1.0, sag - 1.2)
                v = self._koy(ad, p + n * e0, a + (math.pi / 2 if e1 > e0 else -math.pi / 2))
                self.K.append({"tur": "yuruyen", "v": v, "p": p, "u": u, "n": n, "a": a, "e1": e1, "yon": 1 if e1 > e0 else -1, "hiz": d["hiz"], "tetik": d["tetik"], "basladi": False, "poli": None})
            else:
                q, f = p + n * d["yan"], a + d["don"]
                z0 = self._zemin(q)                         # insan KONMADAN once: yoksa isin insanin basina carpar ve insan havada kalir
                v = self._koy(ad, q, f)
                w.tick()
                v.set_simulate_physics(False)
                w.tick()
                for _ in range(3):                          # yaya_sinavi/carla_kos.py ile ayni yatirma (30 cm)
                    v.set_transform(carla.Transform(carla.Location(float(q[0]), float(-q[1]), z0 + 0.15), carla.Rotation(yaw=-math.degrees(f), pitch=90)))
                    w.tick()
                i, j = np.array([math.cos(f), math.sin(f)]), np.array([-math.sin(f), math.cos(f)])
                self.K.append({"tur": "yatan", "v": v, "poli": Polygon([q + i * s * 0.85 + j * r * 0.25 for s, r in ((1, 1), (-1, 1), (-1, -1), (1, -1))])})

    def _zemin(self, q):
        z = self.w.ground_projection(self.carla.Location(float(q[0]), float(-q[1]), 3.0), 10.0)
        return z.location.z if z else 0.0

    def _koy(self, ad, q, a):
        b = self.bl.find(ad)
        z = self._zemin(q)
        for dz in (1.0, 1.4, 2.0, 3.0):
            v = self.w.try_spawn_actor(b, self.carla.Transform(self.carla.Location(float(q[0]), float(-q[1]), z + dz), self.carla.Rotation(yaw=-math.degrees(a))))
            if v:
                self.A.append(v)
                return v
        raise RuntimeError("insan konamadı")

    def ilerle(self, sim):
        from shapely.geometry import Point, Polygon
        yer, G = np.array([sim.x, sim.y]), None
        govde = lambda: Polygon(sim.arac.kose(sim.x, sim.y, sim.aci))
        for k in self.K:
            if k["tur"] == "yuruyen":
                l = k["v"].get_location()
                q = np.array([l.x, -l.y])
                on = (k["p"] - yer) @ k["u"]
                if not k["basladi"] and abs((k["p"] - yer) @ k["n"]) < 7 and abs(on) - sim.arac.on < k["tetik"] and (abs(on) > sim.arac.on or on > 0):
                    k["basladi"] = True
                if k["basladi"]:
                    v = k["hiz"] if (k["e1"] - (q - k["p"]) @ k["n"]) * k["yon"] > 0 else 0.0
                    y = k["n"] * k["yon"]
                    if v and abs(sim.hiz) < 0.1 and np.hypot(*(q - yer)) < 12 and govde().distance(Point(q + 0.7 * y)) < 0.45:
                        v = 0.0                             # tir DURURKEN yaya govdesine yurumez, yol acilana kadar bekler (yaya_sinavi/OLCUT.md'deki kural)
                    k["v"].apply_control(self.carla.WalkerControl(self.carla.Vector3D(float(y[0]), float(-y[1]), 0.0), float(v)))
                poli = Point(q).buffer(0.25)
            else:
                q, poli = np.array(k["poli"].centroid.coords[0]), k["poli"]
            if np.hypot(*(q - yer)) < 25:
                G = G or govde()
                u = G.distance(poli)
                if u < self.en and abs(sim.hiz) > 0.1:      # en yakin gecis: tir hareket ederken
                    self.en, self.en_an = u, (k["tur"], round(sim.t, 1), round(sim.hiz, 2))
                if u <= 0 and not sim.carpti:
                    sim.carpti, self.carpti = True, k["tur"]

    def dondur(self):
        """Duraklatmada: yuruyenler oldugu yerde durur (ilerle() onlari yeniden yurutur)."""
        for k in self.K:
            if k["tur"] == "yuruyen":
                y = k["n"] * k["yon"]
                k["v"].apply_control(self.carla.WalkerControl(self.carla.Vector3D(float(y[0]), float(-y[1]), 0.0), 0.0))

    def kapat(self):
        for a in self.A:
            try:
                a.destroy()
            except RuntimeError:
                pass
        self.A = []


# ---------------------------------------------------------------- kamera
class Kamera:
    """Tek kamera; her adimda tirin izine gore tasinir. Kareler JPEG olarak sunucuya gider.
    Kamera KOR_SN boyunca kare vermezse yeniden acilir. en_uzun: sayfaya giden iki YENI kare arasindaki en uzun gercek sure."""
    KOR_SN = 1.5

    def __init__(self, w, yolla, secili):
        import carla
        self.carla, self.w, self.yolla, self.sec, self.s, self.ad = carla, w, yolla, secili, None, None
        self.q, self.iz, self.yum, self.n = queue.Queue(), [], None, 0
        self.bekleyen, self.giden = None, 0
        self.son_kare, self.en_uzun, self.en_uzun_an, self.say, self.yeniden, self.gorulen = None, 0.0, None, 0, 0, time.time()

    def _ac(self, ad):
        if self.s:
            self.s.stop()
            self.s.destroy()
        b = self.w.get_blueprint_library().find("sensor.camera.rgb")
        for k, v in dict(image_size_x=KARE_BOY[0], image_size_y=KARE_BOY[1], fov=KAMERA[ad], sensor_tick=0.0, motion_blur_intensity=0.0).items():
            b.set_attribute(k, str(v))
        self.s = self.w.spawn_actor(b, self.carla.Transform(self.carla.Location(0, 0, 60)))
        self.q = queue.Queue()
        self.s.listen(self.q.put)
        self.ad, self.yum, self.gorulen = ad, None, time.time()

    def once(self, x, y, a):
        ad = self.sec["ad"]
        if ad != self.ad:
            self._ac(ad)
        elif time.time() - self.gorulen > self.KOR_SN:      # dunya ilerledigi halde kare gelmiyor
            self.yeniden += 1
            self._ac(ad)
        p, u = np.array([x, y]), np.array([math.cos(a), math.sin(a)])
        if not self.iz:
            self.iz = [p - u * d for d in np.arange(30, 0, -0.5)]
        if np.hypot(*(p - self.iz[-1])) > 0.5:
            L = np.array(self.iz[-70:])                     # geri giderken izin sonunu geri al
            j = int(np.hypot(*(L - p).T).argmin())
            if j < len(L) - 3 and np.hypot(*(L[j] - p)) < 1.5:
                del self.iz[len(self.iz) - len(L) + j + 1:]
            else:
                self.iz.append(p)
            if len(self.iz) < 40:
                self.iz = [p - u * d for d in np.arange(30, 0, -0.5)]
        if ad == "arka":
            g, bak, z, zb = np.mean(self.iz[-34:-26], axis=0), p + 7 * u, 6.8, 1.4
        elif ad == "kus":
            g, bak, z, zb = p - 9 * u, p + 7 * u, 30.0, 0.0
        else:
            g, bak, z, zb = p + 17 * u, p + 2 * u, 3.4, 1.6
        h = np.r_[g, bak]
        self.yum = h if self.yum is None else self.yum + (h - self.yum) * (0.14 if ad != "on" else 0.10)
        gx, gy, bx, by = self.yum
        self.s.set_transform(self.carla.Transform(self.carla.Location(float(gx), float(-gy), z), self.carla.Rotation(yaw=-math.degrees(math.atan2(by - gy, bx - gx)), pitch=math.degrees(math.atan2(zb - z, math.hypot(bx - gx, by - gy))))))

    def sonra(self, an=0.0, her=False):
        """an: benzetim saati (kayit icin). her: iki adimda bir yerine her karede yolla (duraklatma)."""
        while not self.q.empty():
            self.bekleyen = self.q.get()
            self.gorulen = time.time()
        m = self.bekleyen
        self.n += 1
        if m is not None and (her or self.n - self.giden >= 2):      # son karenin uzerinden 2 adim gectiyse. (Eskiden yalniz CIFT adimda bakiliyordu: kare hep tek adima denk gelince goruntu 82 sn dondu.)
            import cv2
            self.bekleyen, self.giden = None, self.n
            K = np.frombuffer(m.raw_data, np.uint8).reshape(m.height, m.width, 4)[:, :, :3]
            self.yolla({"t": "kare", "jpg": cv2.imencode(".jpg", K, [cv2.IMWRITE_JPEG_QUALITY, 80])[1].tobytes()})
            t = time.time()
            if self.son_kare is not None and t - self.son_kare > self.en_uzun:
                self.en_uzun, self.en_uzun_an = t - self.son_kare, round(an, 1)
            self.son_kare, self.say = t, self.say + 1

    def kapat(self):
        if self.s:
            self.s.stop()
            self.s.destroy()
            self.s = None


# ---------------------------------------------------------------- surucu
class Surus:
    def __init__(self, yolla, canli=True, gercek_zaman=True):
        """canli: kamera acik. gercek_zaman: gercek zamandan hizli gitme (sayfada izlenirken); sinavda kapali."""
        self.yolla, self.canli, self.gercek_zaman = yolla, canli, gercek_zaman
        self.cs, self.c, self.w, self.sahne = CarlaSunucu(lambda p: yolla({"t": "carla", "pid": p})), None, None, None
        self.arac_kod, self.rota, self.engeller, self.tohum = "tir", None, [], 1
        self.kam, self.dur, self.incele = {"ad": "arka"}, threading.Event(), None

    def durum(self, metin):
        self.yolla({"t": "asama", "metin": metin})

    def ac(self):
        """CARLA + dunya. Sunucu cokmusse yeniden acar."""
        import carla
        from canli import sahne as SA, yolagi
        from sim_carla import sim as S
        if self.w is not None:
            try:
                self.c.set_timeout(20)
                self.w.get_snapshot()
                self.c.get_server_version()
                self.c.set_timeout(60)
                return
            except RuntimeError:
                self.w = None
        self.durum("CARLA açılıyor")
        self.c = self.cs.ac()
        w = self.c.get_world()
        if self.cs.pid is None and w.get_map().name.endswith("OpenDriveMap") and len(w.get_map().to_opendrive()) == len(yolagi.xodr_carla().encode()):
            self.w = w                                      # sehir zaten kurulu (acik birakilmis CARLA): yalniz uzerindekileri kaldir
            S.senkron(w)
            w.tick()                                        # yeni istemci, ilk adima kadar dunyadaki nesneleri goremez
            L = [a for a in w.get_actors() if a.type_id.startswith(("vehicle.", "sensor.", "walker.", "static.prop."))]
            for a in L:
                if a.type_id.startswith("sensor.") and a.is_listening:
                    a.stop()
            self.c.apply_batch_sync([carla.command.DestroyActor(a) for a in L], True)
        else:
            self.durum("Şehir kuruluyor (yaklaşık yarım dakika)")
            self.w = SA.dunya(self.c)
        self.cs.yardimci_kapat()
        S.senkron(self.w)
        self.w.tick()
        self.durum("Binalar hazırlanıyor")
        self.sahne = SA.Sahne(self.c, self.w)
        if self.rota is not None:
            self.sahne.on_hazirla(self.rota)
        self.w.tick()                                       # es zamanli kipte kalir: surus yokken adim atilmaz, CARLA islemci harcamaz (serbest kipte 4 cekirdek yiyordu)
        self.durum("3B şehir hazır")

    # ---- engeller ----
    def engel_yolla(self):
        L = []
        for d in self.engeller:
            L.append({"tur": d["tur"], "ad": d["ad"], "yer": derece([d["yer"][:2]])[0], "cizgi": derece(d["poligon"]) if "poligon" in d else None})
        self.yolla({"t": "engel", "engeller": L, "tohum": self.tohum})

    def engel_kur(self, kip, tohum=None):
        from canli import gercek, sahne as SA, yolagi
        if tohum is not None:
            self.tohum = int(tohum)
        self.engeller = gercek.rastgele(yolagi.harita(), self.rota, self.arac_kod, self.tohum, SA._enkaz()) if kip == "rastgele" and self.rota is not None else []

    # ---- yolculuk ----
    def _yuzde(self, metin):
        """-> yukle() icin bildirim islevi: sayfaya en cok saniyede 5 kez '<metin>: %..' gider."""
        son = [0.0, -1]

        def f(oran):
            y = int(100 * min(1.0, oran))
            if y != son[1] and (time.time() - son[0] > 0.2 or y in (0, 100)):
                son[:] = time.time(), y
                self.yolla({"t": "yukleme", "metin": metin, "yuzde": y})
        return f

    def _surucu(self, d, arac):
        """Yeni surucu (T5 + canli/surucu.py), taramadan gelen kapali yollarla. Sayfadaki rota da ayni sinif ve degerlerle hesaplanir (canli/rota.surucu_plani)."""
        from beyin.ayar import T5
        from canli import yolagi
        from canli.hizli_rota import AracRota
        from canli.surucu import MANEVRA_M, CanliBeyin
        from sim_carla import sim as S
        h = yolagi.harita()
        sv = AracRota(h, d["yasak"], d["imkansiz"], MANEVRA_M)
        sv.kapali, sv.ceza = {int(p): list(i) for p, i in d["kapali"].items()}, {int(p): float(v) for p, v in d["ceza"].items()}
        b = CanliBeyin(h, arac, tuple(d["B"]), servis=sv, ayar=T5, kayma=S.KAYMA[S.BUYUK if d["arac"] == "tir" else S.KAMYON])
        b.imkansiz = set(d["imkansiz"])                     # manevrayla da donulemedigi onceden hesaplanan kavsaklar
        return b

    def _kaydir(self, d, arac, denenen, engel):
        """A'yi ayni seritte ileri/geri kaydirir. Yer yalniz haritadan ve surucunun engelsiz planindan secilir; 3B bilgisi rota tarafina gitmez.
        engel(poz): o yer 3B dunyada enkazin icinde mi (tir oraya konamaz). -> (poz, metre, rota) ya da None"""
        from canli import yolagi
        h = yolagi.harita()
        x, y, a = d["A0"]
        p, i = h.bul(x, y, a, yari=1.5, kavsak=False)
        P = h.parcalar[p]
        for m in KAYDIR:
            s = float(P.s[i]) + m
            if m in denenen or s < arac.arka + 1.0 or P.uz - s < arac.on + 2.0:
                continue
            denenen.add(m)
            j = int(np.abs(P.s - s).argmin())
            poz = (float(P.xy[j][0]), float(P.xy[j][1]), float(P.aci[j]))
            if engel(poz):
                continue
            r = self._surucu(d, arac).ilk_plan(poz)
            if r is not None:
                return poz, m, r[1][1]
        return None

    def kos(self, d):
        """d: A, B (yerel poz), arac, kapali, ceza, yasak, imkansiz, kapali_kenar, parcalar (cizilen rota). -> karne"""
        from canli import erisim, sahne as SA
        from shapely.geometry import Polygon
        from shapely.ops import unary_union
        from sim_carla import sahne as SH, sim as S
        self.ac()
        w, arac = self.w, erisim.arac(d["arac"])
        K = [np.array(q["poligon"]) for q in self.engeller if "poligon" in q]
        E = [Polygon(e).buffer(0) for e in list(SA._enkaz()) + K]
        enkazda = lambda poz: any(Polygon(arac.kose(*poz)).buffer(0.8).intersects(e) for e in E)
        if enkazda(d["A"]):
            return {"vardi": 0, "carpti": 0, "bitis": "baslayamadi", "neden": "A noktası 3B dünyada enkazın içinde kaldı, tır oraya konamadı. A'yı başka yere koy.", "sure_sn": 0.0, "yol_m": 0.0, "yer": derece([d["A"][:2]])[0]}
        S.senkron(w)
        q = w.get_settings()
        q.no_rendering_mode = not self.canli                # kamerasiz kosuda goruntu cizilmez; lidar (isin) etkilenmez
        w.apply_settings(q)
        yig, ins, t0 = [], None, time.time()
        d = {**d, "A0": tuple(d["A"])}
        denenen, kay = set(), 0
        try:
            # 1. rotanin butun cevresi: tir daha konmadi, dunya serbestce ilerler
            self.sahne.hiz = None
            self.sahne.bosalt(self.rota)
            w.tick()
            konan = self.sahne.yukle(self.rota, w.tick, self._yuzde("Çevre yükleniyor"))
            Pl = [SA.yigin_plani(k, i) for i, k in enumerate(K)]
            yig = SA._toplu(self.c, [SH._mesh(w.get_blueprint_library(), y, x_, y_, z_, b_, a_, t_, u_) for L, _ in Pl for y, b_, x_, y_, z_, a_, t_, u_ in L])
            w.tick()
            if not all(yig):
                raise RuntimeError("engel parçaları konamadı")
            izler = [np.array(g.exterior.coords)[:-1] for _, T in Pl if T for g in getattr(unary_union(T), "geoms", [unary_union(T)])]
            ins = Insanlar(w, [q for q in self.engeller if q["tur"] in ("yuruyen", "yatan")])
            yuk = round(time.time() - t0, 1)
            self.durum("Tır A'ya konuyor")
            # 2. yolculuk; ilk plan cikmazsa A ayni yolda kaydirilir (en cok 3 kez)
            for dene in range(KAYDIR_EN_COK + 1):
                r = self._yolculuk(d, arac, SA.moloz_izleri() + izler, ins)
                if not r.pop("ilk_yok") or self.dur.is_set() or dene == KAYDIR_EN_COK:
                    break
                y = self._kaydir(d, arac, denenen, enkazda)
                if y is None:
                    break
                d["A"], m, rota = y
                kay, d["parcalar"] = m, rota["parcalar"]
                c = self._surucu(d, arac).servis.cizgi(rota)[0]
                self.rota = c
                self.yolla({"t": "a_kaydi", "metre": m, "A": derece([d["A"][:2]])[0], "rota": derece(c), "uzunluk": round(float(np.hypot(*np.diff(c, axis=0).T).sum()))})
                self.sahne.hiz = None
                self.sahne.yukle(c, w.tick, self._yuzde("Yeni yolun çevresi yükleniyor"))
            r.update(a_kayma_m=kay, a_deneme=dene, yukleme_sn=yuk, yuklenen=konan)
            return r
        finally:
            self.sahne.hiz = None
            if ins:
                try:
                    ins.kapat()
                except RuntimeError:
                    pass
            try:
                import carla
                self.c.apply_batch_sync([carla.command.DestroyActor(q) for q in yig], True)
            except RuntimeError:
                self.w = None

    def _yolculuk(self, d, arac, poligonlar, ins):
        """Tiri d["A"]'ya koyar ve surer. -> karne (ilk_yok: A'dan hic plan cikmadi)"""
        from concurrent.futures import ThreadPoolExecutor, TimeoutError as Gec
        from araclar.konum_hatasi import yap
        from araclar.kosu import kos
        from canli import gercek, yolagi
        from canli.carla_sim import CanliSim
        from sim_carla import sim as S
        w, sim, kam = self.w, None, None
        son = {"olay": 0, "t": -9.0, "bas": time.time(), "rota_no": 0, "yukle": False}
        bek = {"yol_yukleme_sn": 0.0, "yol_yukleme": 0, "plan_sn": 0.0, "plan_en_uzun_sn": 0.0, "durakta_kayma_m": 0.0}
        havuz = ThreadPoolExecutor(1)
        try:
            sim = CanliSim(w, *d["A"], poligonlar=poligonlar, kamyon=S.BUYUK if d["arac"] == "tir" else S.KAMYON, kaldirim=True, zemin_isin=False)      # sahne duz: yukseklik dogrudan yol duzeyinden (isinsal ayirma yokus icindi; kaldirim + alcak zemini 30 cm'lik engel sanabiliyordu)
            sim.poli = YakinListe(sim.poli, lambda: (sim.x, sim.y))
            b = self.beyin = self._surucu(d, sim.arac)      # self.beyin: inceleme icin (canli/sinav.py)
            sv, b.istenen = b.servis, set(d["parcalar"])
            son["cizilen"] = son["ilk_cizilen"] = sv.yollar({"parcalar": d["parcalar"]})
            kam = Kamera(w, self.yolla, self.kam) if self.canli else None
            asil, dusun, self.iz, self.kh, self.degisen = sim.uygula, b.adim, [], [], []
            self.yavas = []

            def dur_adimi():
                """Duraklatma: tir frende, insanlar donuk, surucunun saati (sim.adim_no) durur; dunya yalniz goruntu ve yukleme icin ilerler."""
                sim._bosalt()
                ins.dondur()
                sim.v.apply_control(S.carla.VehicleControl(brake=1.0, hand_brake=True))
                if kam:
                    kam.once(sim.x, sim.y, sim.aci)
                w.tick()
                if kam:
                    kam.sonra(sim.t, her=True)

            def durakla(f):
                """f()'i, tir kipirdamadan calistirir; ne kadar kaydigini olcer."""
                p = S.poz(sim.v.get_transform(), sim.arka_x)
                f()
                q = S.poz(sim.v.get_transform(), sim.arka_x)
                bek["durakta_kayma_m"] = max(bek["durakta_kayma_m"], math.dist(p[:2], q[:2]))

            sim.gozlem()
            durakla(lambda: [dur_adimi() for _ in range(OTURMA)])      # goruntu otursun; surus ve sure bundan sonra baslar
            self.sahne.hiz, self.sahne.suruste = (lambda: sim.hiz), 0
            if kam:
                kam.en_uzun, kam.son_kare = 0.0, time.time()
            self.durum("Sürüyor")
            son["bas"] = time.time()

            def adim(g):
                """Surucunun dusunmesi. Uzarsa ve tir duruyorsa goruntu akmaya devam eder (duraklatma); tir gidiyorsa dunya bekler."""
                t = time.time()
                is_ = havuz.submit(dusun, g)
                try:
                    return is_.result(0.3)
                except Gec:
                    pass
                if abs(sim.hiz) < 0.05:
                    def bekle():
                        n = 0
                        while not is_.done():
                            if self.dur.is_set():
                                break
                            dur_adimi()
                            n += 1
                            if n % 10 == 1 and time.time() - t > 1.0:
                                self.yolla({"t": "plan", "sn": round(time.time() - t, 1)})
                            time.sleep(0.05)
                    durakla(bekle)
                k = is_.result()
                g_ = time.time() - t
                bek["plan_sn"] += g_
                bek["plan_en_uzun_sn"] = max(bek["plan_en_uzun_sn"], g_)
                if g_ > 1.0:
                    self.yavas.append((round(sim.t, 1), round(g_, 1), b.durum))
                son["bas"] += g_
                return k

            def uygula(k):
                if self.dur.is_set():
                    raise Durdu()
                if b.rota_no != son["rota_no"]:
                    son["rota_no"] = b.rota_no
                    self._rota_degisti(sim, b, son)
                    son["yukle"] = any(self.sahne.eksik(son["cizgi"]))
                if son["yukle"]:                            # yeni yolun cevresi eksik: once dur, sonra yukle
                    if abs(sim.hiz) < 0.03:
                        t = time.time()
                        durakla(lambda: (self.sahne.yukle(son["cizgi"], dur_adimi, self._yuzde("Yeni yolun çevresi yükleniyor")), [dur_adimi() for _ in range(OTURMA)]))
                        t = time.time() - t
                        son["yukle"], son["bas"] = False, son["bas"] + t
                        bek["yol_yukleme_sn"], bek["yol_yukleme"] = bek["yol_yukleme_sn"] + t, bek["yol_yukleme"] + 1
                        self.durum("Sürüyor")
                    else:
                        from beyin.arayuz import Komut
                        k = Komut(k.direksiyon, 0.0, 1.0, k.geri)
                ins.ilerle(sim)
                if kam:
                    kam.once(sim.x, sim.y, sim.aci)
                asil(k)
                if kam:
                    kam.sonra(sim.t)
                n = sim.adim_no
                if b.konum.poz and n % 4 == 0:
                    self.kh.append((sim.t, b.konum.poz[0] - sim.x, b.konum.poz[1] - sim.y, math.degrees(b.konum.poz[2] - sim.aci), sim.aci))
                if n % 5 == 0:
                    self._bildir(sim, b, son)
                if self.canli and self.gercek_zaman:        # gercek zamandan hizli gitme: izlenebilsin
                    f = son["bas"] + sim.t - time.time()
                    if f > 0:
                        time.sleep(min(f, 0.2))
                    elif f < -0.5:
                        son["bas"] -= f + 0.5
            sim.uygula, b.adim = uygula, adim
            t0 = time.time()
            try:
                r = kos(sim, b, hata=yap("sabit", 0.6, 1), sure_sinir=SURE)
            except Durdu:
                r = {"vardi": 0, "carpti": int(sim.carpti), "bitis": "durduruldu", "sure_sn": round(sim.t, 1), "yol_m": round(float(np.hypot(*np.diff(np.array(self.iz + [(sim.x, sim.y)]), axis=0).T).sum()), 1)}
            self.durum("Sürüş bitti, karne hazırlanıyor")   # son kareden sonra kutuda gercek neden yazsin
            self._bildir(sim, b, son, True)
            r["ilk_yok"] = bool(b.ilk_yok)
            r["neden"] = neden(r, sim, ins, b)
            q = np.array(self.kh[8:]) if len(self.kh) > 12 else np.zeros((1, 5))
            r["konum_yan_p95_m"] = round(float(np.percentile(np.abs(-q[:, 1] * np.sin(q[:, 4]) + q[:, 2] * np.cos(q[:, 4])), 95)), 2)      # surucunun kendini sandigi yer ile gercek yer
            r["yer"] = derece([(sim.x, sim.y)])[0]
            r["kalan_kus_m"] = round(math.dist((sim.x, sim.y), d["B"][:2]))
            r["insan_en_yakin_m"] = round(ins.en, 2) if ins.en < 90 else None
            r["insan_en_yakin_an"] = "%s %.1f sn, %.2f m/sn" % ins.en_an if ins.en_an else None
            r["carpanlar"] = " ".join(sorted({q for _, q in sim.carpanlar}))
            r["bildirim_sayisi"] = len(sv.bildirimler)
            r["ilk_ayni"] = int(b.ilk_rota is not None and sv.yollar(b.ilk_rota) == son["ilk_cizilen"])
            r["rota_degisimi"], r["rota_neden"] = len(self.degisen), " | ".join("%.0f: %s" % q for q in self.degisen)
            r["suruste_konan"] = self.sahne.suruste
            r["kare_bosluk_sn"], r["kare_bosluk_an"] = (round(max(kam.en_uzun, time.time() - (kam.son_kare or t0)), 2), kam.en_uzun_an) if kam else (None, None)
            r["kare_say"], r["kamera_yeniden"] = (kam.say, kam.yeniden) if kam else (None, None)
            r.update({k: round(v, 2) for k, v in bek.items()})
            r["yapilan_manevra"] = sum(o["olay"] == "manevra" for o in b.olay)
            r["dusunme_sn"], r["dusunme_en_uzun_sn"] = round(sum(q[1] for q in self.yavas), 1), max([q[1] for q in self.yavas], default=0.0)
            r["dar"] = [(o["olay"], round(o["t"], 1), o.get("parca"), o.get("uzaklik")) for o in b.olay if o["olay"] in ("dar_kavsak", "manevra", "manevra_birakildi")]
            r["olaylar"] = " ".join("%s@%.0f" % (o["olay"], o["t"]) for o in b.olay if o["olay"] != "alcak_engel")[:900]
            r["kare_sn"] = round(sim.adim_no / max(time.time() - t0, 0.1), 1)
            r["sahne"] = self.sahne.sayi()
            r["model"] = gercek.karne_yollar(yolagi.graf(), {tuple(q) for q in d["kapali_kenar"]})
            return r
        finally:
            havuz.shutdown(wait=True)                       # surucu hala dusunuyorsa bitsin: ayni nesneleri kullaniyor
            for q in (kam, sim):
                if q:
                    try:
                        q.kapat()
                    except RuntimeError:
                        pass

    def _rota_degisti(self, sim, b, son):
        """Surucu yeni bir rota aldi. Cizilenin kalaniyla ayniysa sayfada bir sey degismez; degilse yeni rota ve nedeni gider."""
        r, sv = b.son_rota, b.servis
        son["cizgi"] = c = sv.cizgi(r)[0]
        y, eski = sv.yollar(r), son["cizilen"]
        ayni = any(eski[i:] == y for i in range(len(eski)))
        if not ayni:
            ilk = b.rota_no == 1
            bil = len(sv.bildirimler)
            n = b.rota_neden if ilk and b.rota_neden else "yol kapalı çıktı, bildirildi" if bil > son.get("bil", 0) else "önündeki dar kavşak buradan dönülemedi" if not ilk else "çizilen rota bu yerden sürülemedi"
            son["bil"] = bil
            self.degisen.append((sim.t, n))
            self.yolla({"t": "yeni_rota", "sn": round(sim.t, 1), "rota": derece(c), "uzunluk": round(float(np.hypot(*np.diff(c, axis=0).T).sum())), "manevra": sv.manevra_say(r), "neden": n})
        son["cizilen"] = y
        son["kal"] = np.r_[0, np.cumsum(np.hypot(*np.diff(c, axis=0).T))]

    def _bildir(self, sim, b, son, zorla=False):
        from beyin.anlat import anlat
        self.iz.append((sim.x, sim.y))
        for o in b.olay[son["olay"]:]:
            ad = o["olay"]
            if self.incele is not None and ad in ("gecis", "bak", "insan_olabilir", "son_an_freni", "kapali_bildirildi"):      # gelistirme: ne gordu de boyle dedi
                self.incele.append((ad, round(o["t"], 1), (sim.x, sim.y, sim.aci), b.algi.engel_ham.copy(), [q.copy() for q in b.algi.yatan.nokta], b.algi._engel.copy(), [list(z) for z in b.algi.alcak.values() if len(z) == 6], (sim.v.get_transform().rotation.pitch, sim.v.get_transform().rotation.roll, sim.v.get_transform().location.z, sim.yol_dz)))
            if ad in OLAY:
                ilk = ad == "yeni_rota" and b.rota_no == 1
                if ad == "yeni_rota" and not ilk:           # rota gercekten degistiyse _rota_degisti yazar; manevradan sonra ayni rotayi surdurmek olay degil
                    continue
                m = "Yola çıktı" if ilk else OLAY[ad]
                if o.get("bosluk") is not None and o["bosluk"] < 50 and ad in ("gecis", "kapali_bildirildi"):
                    m += " (boşluk %s m)" % ("%.1f" % o["bosluk"]).replace(".", ",")
                self.yolla({"t": "olay", "sn": o["t"], "metin": m, "onemli": ad in ONEMLI, "kapali": derece([o["yer"]])[0] if ad == "kapali_bildirildi" and o.get("yer") else None})
        son["olay"] = len(b.olay)
        if zorla or time.time() - son["t"] > 0.2:
            son["t"] = time.time()
            kisa, cumle, sinif = anlat(b)
            kal = None
            if "cizgi" in son:                              # B'ye kalan yol: butun rota boyunca (dar kavsaga degil)
                i = int(np.hypot(*(son["cizgi"] - (sim.x, sim.y)).T).argmin())
                kal = float(son["kal"][-1] - son["kal"][i])
            self.yolla({"t": "durum", "yer": derece([(sim.x, sim.y)])[0], "kose": derece(sim.arac.kose(sim.x, sim.y, sim.aci)), "hiz": round(abs(sim.hiz) * 3.6, 1), "kalan": round(kal) if kal is not None else None, "sn": round(sim.t, 1), "kisa": kisa, "cumle": cumle, "sinif": sinif})


def neden(r, sim, ins, beyin=None):
    b = r["bitis"]
    if b == "YOL_YOK" and beyin is not None and beyin.ilk_yok:
        return "A'dan yola çıkacak bir dönüş bulamadı; durdu."
    if r["vardi"]:
        return "Hedefe vardı."
    if b == "durduruldu":
        return "Durdur düğmesine basıldı."
    if r["carpti"]:
        return "Çarptı: %s." % ({"yuruyen": "yürüyen insan", "yatan": "yerde yatan insan"}.get(ins.carpti) or "enkaz ya da bina")
    if b == "YOL_YOK" and not r.get("bildirim"):            # yol kapanmadi; surucu dar kavsakta donus bulamadi
        return "Durduğu yerden dönüp çıkacak bir manevra bulamadı; durdu."
    return {"YOL_YOK": "Kapalı yolu bildirdi, ama başka çıkış bulamadı; durdu.", "TAKILDI": "Takıldı; durdu.", "yol disi": "Gövdesi yoldan 0,5 m'den çok taştı; sürüş kesildi.", "sure doldu": "10 dakikalık süre doldu."}.get(b, "Beklenmeyen bitiş: %s." % b)


def ana(boru):
    """Surec girisi: komutlari okur, uzun isi (kos) ayni is parcaciginda yapar; dur ve kamera okuyucuda aninda islenir."""
    import faulthandler
    import signal
    faulthandler.register(signal.SIGUSR1)                   # takilirsa: kill -USR1 <pid> -> logs/canli/sunucu.log
    sys.path.insert(0, A.KOK)
    signal.signal(signal.SIGINT, signal.SIG_IGN)            # Ctrl+C sunucuya gider; o da "kapat" yollar
    kilit, isler = threading.Lock(), queue.Queue()

    def yolla(d):
        with kilit:
            try:
                boru.send(d)
            except (BrokenPipeError, OSError):
                pass
    s = Surus(yolla)

    def oku():
        while True:
            try:
                k = boru.recv()
            except (EOFError, OSError):
                k = {"k": "kapat"}
            if k["k"] in ("dur", "kapat"):
                s.dur.set()
            if k["k"] == "kamera":
                s.kam["ad"] = k["ad"] if k["ad"] in KAMERA else "arka"
            elif k["k"] != "dur":
                isler.put(k)
            if k["k"] == "kapat":
                return
    threading.Thread(target=oku, daemon=True).start()
    try:
        from canli import sahne as SA, yolagi
        yolagi.harita()
        SA.bina_plani()
        s.ac()
    except Exception as e:
        import traceback
        traceback.print_exc()
        yolla({"t": "asama", "metin": "3B şehir açılamadı: %s" % e, "hata": True})
    while True:
        k = isler.get()
        try:
            if k["k"] == "kapat":
                break
            elif k["k"] == "rota":
                s.rota, s.arac_kod = np.array(k["xy"], float), k["arac"]
                s.engel_kur(k["kip"], k.get("tohum"))
                s.engel_yolla()
                if s.sahne:
                    s.sahne.on_hazirla(s.rota)
            elif k["k"] == "engel_kip":
                s.engel_kur(k["kip"], k.get("tohum"))
                s.engel_yolla()
            elif k["k"] == "engel_ekle":
                from canli import gercek, yolagi
                x, y = A.cevir("EPSG:4326", A.IZDUSUM).transform(k["nokta"][1], k["nokta"][0])
                s.engeller.append(gercek.elle(yolagi.harita(), x, y, k["tur"], s.arac_kod))
                s.engel_yolla()
            elif k["k"] == "engel_sil":
                if 0 <= k["no"] < len(s.engeller):
                    s.engeller.pop(k["no"])
                s.engel_yolla()
            elif k["k"] == "basla":
                s.dur.clear()
                try:
                    r = s.kos(k["d"])
                except RuntimeError as e:
                    s.w = None
                    r = {"vardi": 0, "carpti": 0, "bitis": "sunucu", "neden": "3B benzetim sunucusu cevap vermedi: %s" % str(e)[:120], "sure_sn": 0.0, "yol_m": 0.0}
                yolla({"t": "karne", "r": json.loads(json.dumps(r, default=float))})
        except ValueError as e:
            yolla({"t": "uyari", "metin": str(e)})
        except Exception as e:
            import traceback
            traceback.print_exc()
            yolla({"t": "uyari", "metin": "Beklenmeyen hata: %s" % e})
    s.cs.kapat()
