"""Canli hasar + rota. Tarama her istekte SIFIRDAN baslar; hazir hasar bilgisi okunmaz (canli/tests/test_hazir_yok.py).

Akis: kareyi tara -> bina olasiligi -> dr.model_isaret.uygula (T, S7) -> kapali/belirsiz yollar -> serit haritasina aktar -> beyin.rota A*
      -> rota taranmamis yola degiyorsa orayi da tara, yeniden hesapla ... rota butunuyle taranmis yolda kalana kadar.
Bu dosya 3B dunyanin gercegini (canli/gercek.py) bilmez ve ice aktarmaz.
"""
import functools
import heapq
import math
import threading
import time

import pyproj  # noqa: F401
import numpy as np

from canli import alan as A, erisim, model as M, yolagi

CEVRE_M = 400.0                                             # ilk tarama: A-B kutusu + bu kadar
ETKI_M = 25.0                                               # bir binanin yola etkisi en cok bu kadar uzaktan (belirsiz isaret R; S7 menzili daha kisa)
EN_KISA_M = 60.0
BAS_ON_M = 14.0                                             # A, onundeki kavsaga en az bu kadar kala: surucu manevraya kavsaktan 12 m once hazirlaniyor
ADAY = 5                                                    # A'dan cikilamiyorsa en cok bu kadar yakin serit denenir


def yerel(utm_xy):
    x, y = A.cevir(A.UTM, A.IZDUSUM).transform(*np.asarray(utm_xy, float).reshape(-1, 2).T)
    return np.c_[x, y]


def derece(xy, kaynak=A.IZDUSUM):
    """-> [[enlem, boylam], ...]"""
    lo, la = A.cevir(kaynak, "EPSG:4326").transform(*np.asarray(xy, float).reshape(-1, 2).T)
    return np.round(np.c_[la, lo], 7).tolist()


class Ag:
    """Hasardan bagimsiz, bir kez kurulan bilgi: yollar, serit eslemesi, yol-bina komsulugu."""

    def __init__(self, G_img):
        from scipy.spatial import cKDTree
        from shapely.geometry import box
        from shapely.strtree import STRtree
        from dr import yol_kapatma as K
        self.img, self.G, self.h = G_img, yolagi.graf(), yolagi.harita()
        self.yollar = K.yollar(self.G)
        self.cizgi = [y["cizgi"] for y in self.yollar]
        self.kenar_yol = {(u, v, k): i for i, y in enumerate(self.yollar) for u, v, k, _ in y["kenarlar"]}
        # yol ornekleri (yerel eksen)
        P, D, I = [], [], []
        for i, c in enumerate(self.cizgi):
            n = max(2, int(c.length) + 1)
            q = yerel([c.interpolate(t, normalized=True).coords[0] for t in np.linspace(0, 1, n)])
            t = np.gradient(q, axis=0)
            P.append(q); D.append(np.arctan2(t[:, 1], t[:, 0])); I.append(np.full(n, i))
        self.yol_xy = [np.asarray(q) for q in P]
        P, D, I = np.vstack(P), np.concatenate(D), np.concatenate(I)
        T, h = cKDTree(P), self.h
        self.es = np.full(len(h.N), -1)                     # serit noktasi -> yol no
        kv = np.nonzero(~h.Nk)[0]
        for yari in (6.0, 12.0):                            # once dar (araclar/maras.esle ile ayni); genis yolda yan serit cizgiden 6 m'den uzak olabilir
            q = kv[self.es[kv] < 0]
            if not len(q):
                break
            u, ix = T.query(h.N[q], k=24, distance_upper_bound=yari, workers=-1)
            v = np.isfinite(u)
            j = np.where(v, ix, 0)
            uy = v & (np.abs(np.cos(D[j] - h.Naci[q][:, None])) >= 0.85)
            ilk = uy.argmax(1)
            var = uy.any(1)
            self.es[q[var]] = I[j[var, ilk[var]]]
        # parca -> yollar, sira listesi
        self.parca_yol = {}
        for p in h.parcalar:
            if not p.kavsak:
                self.parca_yol[p.no] = self.es[self._dilim(p)]
        # yola ETKI_M'den yakin binalar (harita yeri)
        g = G_img.harita.geometry.to_numpy()
        self.bina = g
        a, b = STRtree(g).query(self.cizgi, predicate="dwithin", distance=ETKI_M)
        self.yol_bina = [[] for _ in self.yollar]
        for i, j in zip(a, b):
            self.yol_bina[i].append(int(j))
        # goruntunun disina tasan ya da kenarda kesilen binaya komsu yol hicbir zaman bilinemez
        x0, y0, x1, y1 = A.kutu_utm()
        ic = box(x0, y0, x1, y1)
        self.disarida = np.array([not ic.covers(c) or any(not G_img.tam[j] for j in B) for c, B in zip(self.cizgi, self.yol_bina)])
        # eslenmeyen serit: hasari bilinemez, rotaya girmez (kisa kavsak artiklari haric)
        self.bilinemez = {no for no, e in self.parca_yol.items() if (h.parcalar[no].uz > 12 and (e < 0).mean() > 0.5) or any(self.disarida[k] for k in set(e[e >= 0].tolist()))}
        # kare -> yol komsulugu: yolun 25 m cevresini hangi kareler ortuyor
        self.kare_kutu = {k: box(*G_img.kare_kutusu(*k)) for k in G_img.kareler}
        kk = list(self.kare_kutu)
        a, b = STRtree([self.kare_kutu[k] for k in kk]).query(self.cizgi, predicate="dwithin", distance=ETKI_M + M.PAY_M + 5.0)
        self.yol_kare = [set() for _ in self.yollar]
        for i, j in zip(a, b):
            self.yol_kare[i].add(kk[j])
        for i, B in enumerate(self.yol_bina):               # komsu bina uzunsa onu orten kareler de gerekir
            for j in B:
                d = G_img.dilim[j]
                if d:
                    self.yol_kare[i] |= {(r, c) for r, q in enumerate(G_img.R) if q < d[0].stop and q + M.KARO > d[0].start for c, s in enumerate(G_img.C) if s < d[1].stop and s + M.KARO > d[1].start}

    def _dilim(self, p):
        if not hasattr(self, "_bas"):
            self._bas = np.r_[0, np.cumsum([len(q.xy) for q in self.h.parcalar])]
        return slice(self._bas[p.no], self._bas[p.no + 1])

    @functools.lru_cache(maxsize=4)
    def girilir(self, arac):
        """Aracin girip cikabildigi, hasari bilinebilir serit noktalari (kavsak ve kisa parca haric)."""
        yasak, imk, U, oz = erisim.oku(arac)
        h = self.h
        ok = U[h.Np] & ~h.Nk & (self.es >= 0)
        if self.bilinemez:
            ok &= ~np.isin(h.Np, list(self.bilinemez))
        s = np.concatenate([p.s for p in h.parcalar])
        uz = np.concatenate([np.full(len(p.xy), p.uz) for p in h.parcalar])
        L = erisim.arac(arac)
        bas = ok & (s > L.arka + 1.0) & (uz - s > max(L.on + 2.0, BAS_ON_M))      # govde seridin icinde dursun, donuse yaklasacak yer olsun
        return ok, bas, yasak | self.bilinemez, imk | self.bilinemez, oz

    def yerlestir(self, arac, enlem, boylam, bas):
        """Tiklanan yer -> en yakin girilebilir serit noktasi (varsa karsi seridi de). -> [(x, y, aci)], kayma m"""
        G = self.adaylar(arac, enlem, boylam, bas, 1)
        return G[0]

    def adaylar(self, arac, enlem, boylam, bas, n=ADAY):
        """Yakindan uzaga n yol; her biri ([(x, y, aci) kendi seridi, karsi seridi], kayma m)."""
        ok, basla, *_ = self.girilir(arac)
        x, y = A.cevir("EPSG:4326", A.IZDUSUM).transform(boylam, enlem)
        ix = np.nonzero(basla if bas else ok)[0]
        N, Na, Np = self.h.N, self.h.Naci, self.h.Np
        d = np.hypot(*(N[ix] - (x, y)).T)
        out, kul = [], set()
        for j in np.argsort(d)[:4000]:
            i = ix[j]
            if int(Np[i]) in kul:
                continue
            L = [i]
            z = ix[(np.hypot(*(N[ix] - N[i]).T) < 9.0) & (np.cos(Na[ix] - Na[i]) < -0.95)]
            if len(z):
                L.append(z[np.hypot(*(N[z] - N[i]).T).argmin()])
            kul |= {int(Np[k]) for k in L}
            out.append(([(float(N[k][0]), float(N[k][1]), float(Na[k])) for k in L], float(d[j])))
            if len(out) == n:
                break
        return out


class Hasar:
    """Taramanin yollara etkisi (dr.model_isaret.uygula, S7)."""

    def __init__(self, ag, p, yapilan):
        from dr import model_isaret as MI
        T, g = M.esik(), ag.bina
        sev = {int(j): MI.seviye(p[j], T) for j in np.nonzero(p >= MI.ALT)[0]}
        self.isaret = {s: [g[j] for j, q in sorted(sev.items()) if q == s] for s in ("kapat", "belirsiz")}
        n = len(ag.yollar)
        self.kapali, self.belirsiz, self.gecikme = np.zeros(n, bool), np.zeros(n, bool), np.zeros(n)
        if sev:
            G = ag.G.copy()
            MI.uygula(G, self.isaret)
            for i, y in enumerate(ag.yollar):
                D = [G[u][v][k] for u, v, k, _ in y["kenarlar"]]
                self.kapali[i] = any(d.get("closed") for d in D)
                self.belirsiz[i] = not self.kapali[i] and any(d.get("uncertain") for d in D)
                self.gecikme[i] = max(d.get("delay", 0.0) for d in D)
        self.bilinen = np.array([not o and K <= yapilan for o, K in zip(ag.disarida, ag.yol_kare)])

    def servis_verisi(self, ag):
        """-> kapali {parca: [sira]}, ceza {parca: carpan}  (araclar/maras.uydu_bilgisi ile ayni kural)"""
        kapali, ceza = {}, {}
        etkili = np.nonzero(self.kapali | (self.gecikme > 0))[0]
        es = ag.es
        m = np.isin(es, etkili)
        for no in np.unique(ag.h.Np[m]):
            e = ag.parca_yol.get(int(no))
            if e is None:
                continue
            k = [int(i) for i, j in enumerate(e) if j >= 0 and self.kapali[j]]
            if k:
                kapali[int(no)] = k
                continue
            g = sum(self.gecikme[j] / max(ag.cizgi[j].length, 1.0) for j in e if j >= 0)
            if g > 0:
                ceza[int(no)] = 1.0 + g / len(e)
        return kapali, ceza


def servis(ag, arac, kapali, ceza):
    """Aracin rota servisi (canli.hizli_rota.AracRota), taramadan gelen kapali/belirsiz yollarla. Surucu de ayni sinifi ayni degerlerle kurar (canli/surus.py)."""
    from canli.hizli_rota import AracRota
    from canli.surucu import MANEVRA_M
    _, _, yasak, imk, _ = ag.girilir(arac)
    s = AracRota(ag.h, yasak, imk, MANEVRA_M)
    s.kapali, s.ceza = {p: list(i) for p, i in kapali.items()}, dict(ceza)
    return s


def surucu_plani(ag, arac, a, b, kapali, ceza):
    """Surucunun KENDI ilk plani (canli.surucu.CanliBeyin.ilk_plan; T5, engelsiz), tirin konacagi pozdan. -> rota ya da None (A'dan cikilamiyor)"""
    from beyin.ayar import T5
    from canli.surucu import CanliBeyin
    q = CanliBeyin(ag.h, erisim.arac(arac), b, servis=servis(ag, arac, kapali, ceza), ayar=T5)
    q.imkansiz = set(ag.girilir(arac)[3])
    r = q.ilk_plan(a)
    return r[1][1] if r else None


def rota_bul(ag, arac, A_, B_, kapali, ceza, denetle=None):
    """En ucuz surulebilir rota: uzunluk + belirsiz yol cezasi + dar kavsaktaki her manevra icin MANEVRA_M. -> sozluk ya da None
    denetle(a, b): surucunun o pozdan surecegi rota; None donerse o baslangic seridi atlanir. Verilmezse (taslak) kaba rota doner."""
    s = servis(ag, arac, kapali, ceza)
    imk = ag.girilir(arac)[3]

    def yap(r, a, b):
        c, _ = s.cizgi(r)
        e = np.concatenate([ag.parca_yol[p] if p in ag.parca_yol else [-1] for p in r["parcalar"]])
        return {"ham": r, "xy": c, "parcalar": r["parcalar"], "uz": float(np.hypot(*np.diff(c, axis=0).T).sum()), "maliyet": r["uz"], "yollar": sorted(set(int(q) for q in e if q >= 0)), "A": a, "B": b, "manevra": s.manevra_say(r)}
    s.yasak, L = set(imk), []                               # dar kavsaklar da acik: maliyetin alt siniri
    for a in A_:
        yer = ag.h.bul(*a, yari=1.5, kavsak=False)
        hed = s.hedefler(*B_[0])                            # surucuyle AYNI hedefler: B'nin seridi ve karsi seridi
        r = s.rota(yer, hed) if yer and hed else None
        if r:
            L.append((r["uz"], len(L), r, a, B_[0]))
    en = None
    for alt, _, r, a, b in sorted(L):
        if en is not None and alt >= en["maliyet"]:
            break
        if denetle is not None:
            r = denetle(a, b)
        if r is not None and (en is None or r["uz"] < en["maliyet"]):
            en = yap(r, a, b)
    return en


class Istek(threading.Thread):
    """Bir A-B istegi. Olaylar self.olay listesine sirayla eklenir; sayfa kaldigi yerden okur."""

    def __init__(self, ag, f, arac, a, b, tarama=None, tum=True):
        super().__init__(daemon=True)
        self.ag, self.f, self.arac, self.a, self.b, self.tum = ag, f, arac, a, b, tum
        self.tarama = tarama or M.Tarama(ag.img)
        self.ayni = tarama is not None
        self.olay, self.dur, self.sonuc, self.hasar, self.t0 = [], threading.Event(), None, None, time.time()
        self.hazir, self.tamam, self.hata = threading.Event(), threading.Event(), None

    def not_(self, tur, **k):
        self.olay.append({"no": len(self.olay), "tur": tur, "sn": round(time.time() - self.t0, 2), **k})

    # ---- tarama ----
    def _tara(self, kareler, neden):
        for n, (i, j) in enumerate(kareler):
            if self.dur.is_set():
                return
            yeni = self.tarama.isle(i, j, self.f)
            T, B = M.esik(), []
            from dr.model_isaret import seviye
            for b in yeni:
                s = seviye(self.tarama.p[b], T)
                if s:
                    g = self.ag.bina[b]
                    B.append({"p": round(float(self.tarama.p[b]), 3), "seviye": s, "cizgi": derece(np.array(max(getattr(g, "geoms", [g]), key=lambda q: q.area).exterior.coords)[:, :2], A.UTM)})
            self.not_("kare", id="%d-%d" % (i, j), bina=B, bakilan=len(yeni), n=len(self.tarama.yapilan), neden=neden, kalan=len(kareler) - n - 1)

    def _yol_olayi(self):
        self.hasar = H = Hasar(self.ag, self.tarama.p, self.tarama.yapilan)
        self.not_("yol", kapali=[derece(self.ag.yol_xy[i]) for i in np.nonzero(H.kapali)[0]], belirsiz=[derece(self.ag.yol_xy[i]) for i in np.nonzero(H.belirsiz)[0]],
                  bilinmiyor=[derece(self.ag.yol_xy[i][:: max(1, len(self.ag.yol_xy[i]) // 6)].tolist() + [self.ag.yol_xy[i][-1].tolist()]) for i in np.nonzero(~H.bilinen)[0]],
                  kapat_bina=len(H.isaret["kapat"]), belirsiz_bina=len(H.isaret["belirsiz"]))
        return H

    def _sira(self, kareler):
        """A-B dogrusuna yakin kare once."""
        from shapely.geometry import LineString
        z = LineString(np.c_[A.cevir(A.IZDUSUM, A.UTM).transform([self.A_[0][0], self.B_[0][0]], [self.A_[0][1], self.B_[0][1]])])
        return sorted(kareler, key=lambda k: (z.distance(self.ag.kare_kutu[k].centroid), k))

    def _rota_ver(self, r, H, kapali, ceza, ka, tur, yenilendi=False):
        ag, sn = self.ag, self.sonuc["sn"] if yenilendi else round(time.time() - self.t0, 2)      # sure: ilk rotanin cizildigi an
        self.sonuc = {**r, "kapali": kapali, "ceza": ceza, "sn": sn, "tur": tur}
        self.not_("rota", rota=derece(r["xy"]), uzunluk=round(r["uz"]), sure=sn, belirsiz_m=round(sum(ag.cizgi[i].length for i in r["yollar"] if H.belirsiz[i])), manevra=r["manevra"], kayma=round(ka, 1),
                  A=derece([r["A"][:2]])[0], B=derece([r["B"][:2]])[0], taranan=len(self.tarama.yapilan), gecis=tur, yenilendi=yenilendi)

    def _surulecek(self, kapali, ceza):
        return rota_bul(self.ag, self.arac, self.A_, self.B_, kapali, ceza, lambda a, b: surucu_plani(self.ag, self.arac, a, b, kapali, ceza))

    def run(self):
        try:
            self._calis()
        except Exception as e:                              # sayfa sonsuza kadar beklemesin
            import traceback
            traceback.print_exc()
            self.hata = "%s: %s" % (type(e).__name__, e)
            self.not_("hata", metin=self.hata)
        finally:
            self.hazir.set()
            self.tamam.set()

    def _calis(self):
        from shapely.geometry import box
        ag, T = self.ag, self.tarama
        AA = ag.adaylar(self.arac, *self.a, True)
        (self.A_, ka), son = AA[0], 0
        self.B_, kb = ag.yerlestir(self.arac, *self.b, False)
        self.not_("basla", A=derece([self.A_[0][:2]])[0], B=derece([self.B_[0][:2]])[0], kayma=[round(ka, 1), round(kb, 1)], arac=erisim.ARAC[self.arac][0], kare=len(ag.img.kareler), ayni_tarama=self.ayni)
        if math.dist(self.A_[0][:2], self.B_[0][:2]) < EN_KISA_M:
            self.not_("rota_yok", metin="A ve B çok yakın (en az %d m olmalı)." % EN_KISA_M)
            return
        q = np.c_[A.cevir(A.IZDUSUM, A.UTM).transform([self.A_[0][0], self.B_[0][0]], [self.A_[0][1], self.B_[0][1]])]
        ilk = box(*(q.min(0) - CEVRE_M), *(q.max(0) + CEVRE_M))
        self._tara(self._sira([k for k in ag.img.kareler if k not in T.yapilan and ag.kare_kutu[k].intersects(ilk)]), "A-B çevresi")
        for tur in range(60):
            if self.dur.is_set():
                self.not_("durduruldu")
                return
            H = self._yol_olayi()
            kapali, ceza = H.servis_verisi(ag)
            r = rota_bul(ag, self.arac, self.A_, self.B_, kapali, ceza)
            eksik = set().union(*[ag.yol_kare[i] for i in (r["yollar"] if r else ()) if not H.bilinen[i]]) - T.yapilan if r else set()
            if r is not None and not eksik:                 # butunuyle taranmis: surucu A'dan gercekten cikabiliyor mu?
                r = self._surulecek(kapali, ceza)
                if r is None and son + 1 < len(AA):
                    son += 1
                    self.A_, ka = AA[son]
                    self.not_("taslak", rota=[], uzunluk=0, metin="Tır A'nın bulunduğu yoldan çıkamıyor; A bir yan yola (%s m) alındı." % ("%.1f" % ka).replace(".", ","))
                    continue
                if r is None:
                    self.not_("rota_yok", metin="Yol açık görünüyor ama tır A çevresindeki yollardan dönüp çıkamıyor. A'yı daha geniş bir yola koy.")
                    return
                eksik = set().union(*[ag.yol_kare[i] for i in r["yollar"] if not H.bilinen[i]]) - T.yapilan      # denetim baska seride gectiyse
            if r is None:                                   # taranmamis yol acik sayildigi halde rota yok: tarama arttikca da olmaz
                uc = [ad for ad, L in (("A", self.A_), ("B", self.B_)) if all((q := ag.h.bul(*z, yari=1.5, kavsak=False)) and q[0] in kapali for z in L)]
                self.not_("rota_yok", metin="%s noktasının bulunduğu yol kapalı görünüyor." % " ve ".join(uc) if uc else "Bu araçla A'dan B'ye giden bütün yollar kapalı görünüyor.")
                return
            if not eksik:
                break
            self.not_("taslak", rota=derece(r["xy"][::3]), uzunluk=round(r["uz"]), metin="Rota taranmamış yerden geçiyor; %d kare daha taranıyor." % len(eksik))
            self._tara(self._sira(eksik), "rota taranmamış yerden geçiyor")
        self._rota_ver(r, H, kapali, ceza, ka, tur + 1)
        self.hazir.set()
        if self.tum:                                        # surus sirasinda yol kapanirsa yeni rota da taranmis yolda kalsin
            kalan = self._sira([k for k in ag.img.kareler if k not in T.yapilan])
            self._tara(kalan, "alanın kalanı")
            if self.dur.is_set():
                return
            H = self._yol_olayi()
            kapali, ceza = H.servis_verisi(ag)
            r = self._surulecek(kapali, ceza)               # tir bu bilgiyle planlayacak: cizilen rota da ayni bilgiyle olsun
            if r is not None and r["parcalar"] != self.sonuc["parcalar"] and all(H.bilinen[i] for i in r["yollar"]):
                self._rota_ver(r, H, kapali, ceza, ka, tur + 1, yenilendi=True)
            self.sonuc["kapali"], self.sonuc["ceza"] = kapali, ceza
            self.not_("tarama_bitti", kare=len(T.yapilan), kapat=len(H.isaret["kapat"]), belirsiz=len(H.isaret["belirsiz"]))
