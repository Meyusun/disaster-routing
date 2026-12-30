"""T5 surucusunun 3 km'lik haritaya uyarlanmis hali. beyin/ DEGISMEZ; algi, fren, yaya ve gecis kurallari aynen T5'tir.

Iki fark, ikisi de gelistirme tohumlarinda bulundu (29 Aralik):
1. Manevrada govdenin yol disina sarkma izni 0,6 m yerine 0,15 m (bulunamazsa 0,3 m). Hakem 0,5 m'de surusu kesiyor; bu haritada neredeyse her kavsak manevrayla
   donuldugu icin 0,6 m'lik izin yolculuklari bitiriyordu. Tekerler de kenarin 5 cm icinde kalir (T5: 5 cm disina cikabiliyordu): teker kaldirima cikinca govde
   egiliyor, lidar duz yolu yuksek gorup "yol kapali" diyordu. Ikisi de daha SIKI kosuldur.
2. Yol kapaninca, dar kavsakli cikis izin yalniz son 45 m'sinde araniyordu. 1 km'lik haritada bloklar kisaydi; burada 45-250 m
geride cikis varken surucu "acik yol yok" diyordu. Artik iz boyunca 250 m'ye kadar aranir (tek hamleli cikis icin beyin/ zaten butun izi ariyordu).

Tur 7 (yalniz ROTA SECIMI; algi, fren, yaya ve gecis kurallari yine T5):
3. Her ileri-geri manevra MANEVRA_M metre ek yol sayilir. T5 once manevrasiz yol arar, ne kadar uzun olursa olsun onu secer, yoksa manevrayi 80 m sayardi; bu yuzden
   744 m cizilip 1.873 m gidilebiliyordu. Artik ikisi ayni olcekte karsilastirilir (_ana_yol, _geri_plan).
4. Ilk plan (ilk_plan) sayfada ve tirda ayni islevdir. Tir once cizilen rotayi (istenen) dener; olmazsa serbest planlar ve nedenini yazar (rota_neden).
5. Manevradan sonra takilmanin iki nedeni giderildi (hafif benzetimde, tohum 4, 9, 13): kavsakta ust uste binen baglantilardan yanlis olanda sayilma
   (AracRota._es_rota, _yumusat) ve iki dar kavsak arasindaki kisa blokta geri cekilememe (_geri_izi, _zor_yol_dene).
6. A'dan hicbir plan cikmazsa ilk_yok isaretlenir; canli/surus.py A'yi ayni yolda kaydirir.
"""
import math
import time

import numpy as np

from beyin import yol as Y
from beyin.karar import Beyin

GERI_EN_COK = 250.0
YON_FARK = 0.3                                              # planin ilk metresi tirin yonunden en cok bu kadar (rad) ayrilir
GERI_ART_ARDA = 4                                           # araya manevra girmeden en cok bu kadar kez geri cekilir
GERI_DUZ = 12.0                                             # iz yokken duz geri cekilme (m)
SARKMA = (0.15, 0.3)                                        # manevrada govdenin yol disina en cok sarkmasi (m): once dar, olmazsa genis; izleme sapmasi (~0,25 m) eklenince de 0,5 m'nin altinda kalsin
MANEVRA_M = 200.0                                           # bir ileri-geri manevranin yol karsiligi (m); secimi RAPOR7.md, 4
TEKER = 0.05                                                # tekerler yol kenarinin en az bu kadar icinde


class CanliBeyin(Beyin):
    """servis: canli.hizli_rota.AracRota. istenen: sayfada cizilen rotanin parcalari (yoksa None)."""
    istenen, son_rota, rota_no, rota_neden, ilk_yok, ilk_rota, _serbest, geri_say = None, None, 0, None, False, None, False, 0

    # ---- rota secimi ----
    def _yer(self, poz):
        return self.h.bul(*poz, yari=5.0)

    def _manevrali(self, poz):
        """Dar kavsaklar da acikken en ucuz rota; icinde dar kavsak yoksa None."""
        S, yer = self.servis, self._yer(poz)
        asil = S.yasak
        try:
            S.yasak, S.poz = set(self.imkansiz), poz
            r = S.rota(yer, self.hedefler) if yer else None
        finally:
            S.yasak, S.poz = asil, None
        return r if r is not None and S.manevra_say(r) else None

    def _ana_yol(self, poz, tur=25):
        """T5'in manevrasiz yolu; ama manevrali rota (her manevra MANEVRA_M sayilarak) daha ucuzsa None: cagiran _geri_plan'a duser."""
        if self._serbest:
            return super()._ana_yol(poz, tur)
        if self.durum == "BASLA" and self.istenen:          # tir once cizilen rotayi dener
            if self.istenen & self.servis.dar:
                return None
            return self._istenenle(super()._ana_yol, poz, tur)
        m = self._manevrali(poz)
        if m is not None:
            yer = self._yer(poz)
            r = self.servis.rota(yer, self.hedefler)
            if r is None or m["uz"] < r["uz"]:
                return None
        y = super()._ana_yol(poz, tur)
        return None if y is not None and m is not None and m["uz"] < y[1]["uz"] else y

    def _ana_yol_ara(self, poz, tur):
        self.servis.poz = poz
        try:
            return super()._ana_yol_ara(poz, tur)
        finally:
            self.servis.poz = None

    def _istenenle(self, f, *a):
        self.servis.tercih = frozenset(self.istenen)
        try:
            return f(*a)
        finally:
            self.servis.tercih = None

    def _zor_yol(self, poz, tur=8):
        self.servis.dar |= self.zor_bag
        self.servis.poz, im = poz, set(self.imkansiz)
        try:
            z = super()._zor_yol(poz, tur)
        finally:
            self.servis.poz = None
        if z is None:                                       # bu pozdan olmadi diye donus kalici olarak kapanmaz: 20 cm yandan yapilabiliyor
            self.imkansiz = im
        if z is not None:
            self.zor_rota = self.servis.son                 # _zor_yol'un son sordugu rota, dondurdugu planin rotasidir
        return z

    def ilk_plan(self, poz):
        """A'daki ilk karar. -> ("ana", (Yol, rota)) | ("zor", (plan, rota)) | None. Sayfa da tir da bunu cagirir."""
        y = self._ana_yol(poz)
        if y is not None:
            return "ana", y
        z = self._zor_yol(poz)
        if z is not None:
            return "zor", (z, self.zor_rota)
        self._serbest = True                                # manevrali rota ucuzdu ama yapilamiyor: uzun da olsa manevrasiz yol
        try:
            y = self._ana_yol(poz)
        finally:
            self._serbest = False
        return ("ana", y) if y is not None else None

    def _ilk_karar(self, g):
        """BASLA: once cizilen rota, sonra serbest plan. Konum kestirimi birkac cm yanlis olabilir: T5'teki yana kaydirmalar burada da denenir."""
        P = [(g.x - q * math.sin(g.aci), g.y + q * math.cos(g.aci), g.aci) for q in (0.0, 0.15, -0.15, 0.3, -0.3)]
        if self.istenen and self.istenen & self.servis.dar:
            for p in P[:3]:
                z, im = None, set(self.imkansiz)
                z = self._istenenle(self._zor_yol, p)
                if z is not None:
                    return "zor", (z, self.zor_rota)
                self.imkansiz = im
        ist, self.istenen = self.istenen, None
        if ist:
            self.rota_neden = "çizilen rotanın ilk dönüşü, tırın gördüğü engellerle bu yerden sığmıyor" if len(self._cisimler()) else "çizilen rotanın ilk dönüşü bu yerden sığmıyor"
        for p in P:
            r = self.ilk_plan(p)
            if r is not None:
                return r
        return None

    def _geri_plan(self, g):
        if self.durum == "BASLA":
            r = self._ilk_karar(g)
            if r is None:
                self.ilk_yok = True
                self._not(g.t, "acik_yol_yok")
                self._dur(g, "YOL_YOK")
            elif r[0] == "ana":
                self.sonraki = r[1]
                self._yeni_rota(g)
            else:
                self.zor_rota = r[1][1]
                self._zor_basla(g, r[1][0])
            return
        poz = (g.x, g.y, g.aci)
        m = self._manevrali(poz)
        if m is not None:                                   # geri cikip manevrasiz gitmek daha ucuz degilse once buradan manevra
            G = self._geri_izi(g)
            s, en = np.r_[0, np.cumsum(np.hypot(*np.diff(G[:, :2], axis=0).T))], math.inf
            for d in np.arange(0.0, s[-1] + 0.01, 6.0):
                yer = self._yer(G[min(int(np.searchsorted(s, d)), len(G) - 1)])
                r = self.servis.rota(yer, self.hedefler) if yer else None
                if r is not None:
                    en = min(en, 3.0 * d + r["uz"])
            if m["uz"] <= en and self._zor_yol_dene(g, G, s):
                return
        self._serbest = True
        try:
            super()._geri_plan(g)
        finally:
            self._serbest = False

    def _manevra_gecis(self, g):
        self._serbest = True                                # burada yalniz "vardigi yerden yol var mi" sorulur
        try:
            return super()._manevra_gecis(g)
        finally:
            self._serbest = False

    def _rota_oldu(self, r):
        self.son_rota, self.rota_no = r, self.rota_no + 1
        if self.ilk_rota is None:
            self.ilk_rota = r

    def _yeni_rota(self, g):
        self._rota_oldu(self.sonraki[1])
        super()._yeni_rota(g)

    def _zor_basla(self, g, z):
        self._rota_oldu(self.zor_rota)
        self.geri_say = 0
        super()._zor_basla(g, z)

    def _yumusat(self, ref, a, *k, **q):
        """T5'in egrilik denetimi yolun ilk 4 noktasina bakmaz: tirin yonunden 58 derece ayri baslayan yol "surulebilir" cikiyor, tir manevradan sonra yoldan tasiyordu
        (hafif benzetim, tohum 0). Ilk metrede tirin yonunden YON_FARK'tan cok ayrilan yol reddedilir."""
        y, den = super()._yumusat(ref, a, *k, **q)
        if y is not None:
            i = max(1, int(np.searchsorted(y.s, 1.0)))
            f = np.abs(np.remainder(y.aci[:i] - a + math.pi, 2 * math.pi) - math.pi)
            if f.max() > YON_FARK:
                return None, {"kotu": [0.0], "disari": 0.0, "engel": 0.0}
        return y, den

    # ---- manevra ----
    def _manevra_ara(self, poz, H, sinir=20000):
        """beyin/karar.Beyin._manevra_ara ile ayni; yalniz govde_izin 0,6 yerine SARKMA."""
        from beyin import manevra as M
        E, t0 = self._cisimler(), time.time()
        for izin in SARKMA:
            yer = M.Yer(self.h, self.arac, E, poz[0], poz[1], govde_izin=izin + TEKER, gecit=self.ayar.gecit, yol_engel=self.algi.engel, poz=poz)
            e, u = yer.uygun(H[:, 0], H[:, 1], H[:, 2])
            K = H[(e > 0.15) & (u < -TEKER) & (yer.govde_disi(H[:, 0], H[:, 1], H[:, 2]) < 0.05)]
            P = M.ara(tuple(float(q) for q in poz), K, yer, sinir=sinir, tasma=-TEKER, yanal_tol=0.4, yon_tol=math.radians(8)) if len(K) else None
            if P:
                break
        self.man_hesap += time.time() - t0
        return P

    def _geri_izi(self, g):
        """T5'in izi; manevradan sonra iz silindigi icin kisaysa (iki dar kavsak arasindaki blok) duz geri, govde yolun icinde kaldigi surece en cok GERI_DUZ m uzatilir."""
        G = super()._geri_izi(g)
        if float(np.hypot(*np.diff(G[:, :2], axis=0).T).sum()) >= GERI_DUZ:
            return G
        x, y, a = G[-1]
        u = np.arange(0.5, GERI_DUZ + 0.1, 0.5)
        Q = np.c_[x - u * math.cos(a), y - u * math.sin(a), np.full(len(u), a)]
        B = self.arac.cevre(0.5)
        P = np.stack([Q[:, :1] + B[:, 0] * math.cos(a) - B[:, 1] * math.sin(a), Q[:, 1:2] + B[:, 0] * math.sin(a) + B[:, 1] * math.cos(a)], -1)
        kotu = self.h.disari(P).max(1) > 0.0
        E = self._cisimler()
        if len(E):
            v = E[None] - Q[:, None, :2]
            kotu |= Y.dikdortgen_uzaklik(v @ (math.cos(a), math.sin(a)), v @ (-math.sin(a), math.cos(a)), self.arac)[0].min(1) < 0.3
        n = int(kotu.argmax()) if kotu.any() else len(Q)
        return np.vstack([G, Q[:n]])

    def _zor_yol_dene(self, g, G, s):
        """Dar kavsaktan manevrayla cikis: once bulundugu yerden ve 5-10 m geriden (ucuz olani), sonra iz boyunca GERI_EN_COK'a kadar.
        Bir yerden yapilamayan manevra otekilerden denenirken yapilamaz SAYILMAZ (T5 sayiyordu: 7 m geriden yapilabilecek donus birakiliyordu)."""
        if self.geri_say >= GERI_ART_ARDA:                  # hep geri cekilip hic donemiyorsa birak
            return False
        im, en, uz = set(self.imkansiz), None, float(s[-1])
        for d in [0.0, 5.0, 10.0, 15.0, 30.0, 45.0] + np.arange(55.0, GERI_EN_COK, 10.0).tolist():
            if d > uz or d > 10.0 and en is not None:
                break
            i = min(int(np.searchsorted(s, d)), len(G) - 1)
            self.imkansiz = set(im)
            z = self._zor_yol(tuple(float(q) for q in G[i]))
            if z is not None:
                m = 3.0 * d + self.zor_rota["uz"]
                if en is None or m < en[0]:
                    en = m, d, i, z, self.zor_rota, self.zor_q, self.imkansiz
                if d == 0.0 and self.imkansiz == im:        # en ucuz rota buradan yapilabiliyor: geriye bakmaya gerek yok
                    break
        if en is None:
            self.imkansiz = im
            return False
        _, d, i, z, self.zor_rota, self.zor_q, self.imkansiz = en
        if d < 0.5:
            self._zor_basla(g, z)
        else:
            self.geri_say += 1
            self.zor_geri, self.sonraki = True, None        # T5'teki ile ayni: geri git, orada yeniden planla
            self._yol_ver(self._geri_yolu(G[:i + 1]), geri=True)
            self.durum = "GERI"
            self._not(g.t, "geri", mesafe=round(float(d), 1))
        return True
