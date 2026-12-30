"""Hangi arac hangi yola girip cikabilir? (yalniz geometri, hasar yok)   python -m canli.erisim tir|kucuk

beyin/karar.donus_yasaklari ve surucunun kendi manevra aramasi (Beyin._manevra_ara, T5) kullanilir; burada yalniz cok cekirdege dagitilir.
Boylece rotanin gectigi her dar kavsak, surucunun da (engelsizken) donebildigi kavsaktir. Arama siniri surucununkinden dusuk (6000 / 20000 adim): burada bulunan
her manevrayi surucu de bulur; cok karisik olanlar "donulemez" sayilir.
-> veri/canli/harita/erisim_<arac>.json  {"yasak": tek hamlede donulemeyen, "imkansiz": manevrayla da donulemeyen baglantilar, "ozet"}
"""
import copy
import functools
import glob
import hashlib
import json
import os
import sys
import tempfile
import time
from multiprocessing import get_context

import numpy as np

from canli import alan as A, yolagi
from canli.surucu import SARKMA, TEKER

ARAC = {"tir": ("7,9 m tır", (7.936, 2.891, 4.411, 1.861)), "kucuk": ("5,2 m araç", (5.204, 2.627, 2.665, 1.396))}      # CARLA'da olculen boyutlar (araclar/dar_sokak.py)
SUREC = int(os.environ.get("SUREC", max(1, (os.cpu_count() or 4) - 4)))


def arac(ad):
    from beyin.arac import AracOlcu
    return AracOlcu(*ARAC[ad][1])


class _Dilim(list):
    """Tam liste gibi indekslenir, ama uzerinde donulurken yalniz `sec` gezilir."""

    def __iter__(self):
        return (self[i] for i in self.sec) if hasattr(self, "sec") else super().__iter__()


def _yasak(a):
    from beyin.karar import donus_yasaklari
    ad, sec = a
    h = copy.copy(yolagi.harita())
    h.parcalar = _Dilim(h.parcalar)
    h.parcalar.sec = sec
    with tempfile.TemporaryDirectory() as k:
        return donus_yasaklari(h, arac(ad), k)


def _dene(a):
    """Tek hamlede donulemeyen baglanti: surucunun KENDI manevra aramasiyla (beyin/karar._zor_yol'daki adimlar, T5) yapilabiliyor mu? -> (parca, manevra parca sayisi ya da None)"""
    import math
    from beyin import yol as Y
    from beyin.ayar import T5
    from canli.surucu import CanliBeyin as Beyin
    ad, p = a
    h = yolagi.harita()
    P = h.parcalar

    def uzat(p, yon, m):
        """Gelen / cikan serit: her adimda en duz devam."""
        L, top = [], 0.0
        while top < m:
            q = P[p].once if yon < 0 else P[p].sonra
            if not q:
                break
            uc = P[p].aci[0] if yon < 0 else P[p].aci[-1]
            p = min(q, key=lambda z: (P[z].kavsak, abs(math.remainder((P[z].aci[-1] if yon < 0 else P[z].aci[0]) - uc, 2 * math.pi))))
            L.append(P[p].xy)
            top += P[p].uz
        return L[::-1] if yon < 0 else L
    G, C = uzat(p, -1, 20.0), uzat(p, 1, 28.0)
    if not G or not C:
        return p, None
    B = Beyin.__new__(Beyin)
    B.h, B.arac, B.ayar, B.man_hesap = h, arac(ad), T5, 0.0
    B.algi = type("Bos", (), dict(engel=np.zeros((0, 2)), tum=np.zeros((0, 2))))()
    c, g = np.vstack(G + [P[p].xy] + C), sum(len(q) for q in G)
    yon = np.arctan2(*np.gradient(c, axis=0).T[::-1])
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(c, axis=0).T))]
    son = s[g + len(P[p].xy) - 1]
    H = B._hedef_pozlar(Y.Yol(c, yon, yon * 0, s), son + 5.0, son + 24.0, yan=(0.0, 0.8, 1.6, -0.6))
    for once in (2.0, 7.0, 12.0):
        m = s[g] - once
        if m < 0.5:
            break
        i = int(np.searchsorted(s, m))
        r = B._manevra_ara((float(c[i, 0]), float(c[i, 1]), float(yon[i])), H, sinir=6000) if len(H) else None
        if r:
            return p, len(r)
    return p, None


def _dosya(ad):
    return os.path.join(A.VERI, "harita", "erisim_%s.json" % ad)


def hesapla(ad):
    from araclar.dar_sokak import ulasim
    h, t = yolagi.harita(), time.time()
    kav = [p.no for p in h.parcalar if p.kavsak]
    with get_context("fork").Pool(SUREC) as P:
        yasak = set()
        man = {}
        eski = json.load(open(_dosya(ad))) if os.path.exists(_dosya(ad)) else {}
        if eski.get("xodr") == hashlib.sha1(h.xodr.encode()).hexdigest():       # tek hamle sonucu haritaya ve araca baglidir: yeniden hesaplama
            yasak, kav_ = set(eski["yasak"]), []
        else:
            kav_ = kav
        L = [(ad, kav_[i:i + 40]) for i in range(0, len(kav_), 40)]
        for i, s in enumerate(P.imap_unordered(_yasak, L)):
            yasak |= s
            if i % 50 == 0:
                print("tek hamle %d/%d  %.0f sn" % (i, len(L), time.time() - t), flush=True)
        if eski.get("sarkma", 9) - eski.get("teker", -0.05) >= max(SARKMA) - TEKER and not kav_:   # daha genis izinle donulemeyen, dar izinle hic donulemez
            man = {p: None for p in eski["imkansiz"]}
        for i, (p, n) in enumerate(P.imap_unordered(_dene, [(ad, p) for p in sorted(yasak - set(man))], chunksize=4)):
            man[p] = n
            if i % 1000 == 0:
                print("manevra %d/%d  %.0f sn" % (i, len(yasak), time.time() - t), flush=True)
    imkansiz = {p for p, n in man.items() if n is None}
    top = sum(p.uz for p in h.parcalar if not p.kavsak)
    oran = lambda y: round(100 * sum(p.uz for p, u in zip(h.parcalar, ulasim(h, y)) if u and not p.kavsak) / top, 1)
    oz = {"arac": ARAC[ad][0], "serit_km": round(top / 1000, 1), "kavsak_baglantisi": len(kav), "tek_hamlede_donulemeyen": len(yasak), "manevrayla_da_donulemeyen": len(imkansiz),
          "ulasilan_yuzde_tek_hamle": oran(yasak), "ulasilan_yuzde_manevrayla": oran(imkansiz), "kisitsiz_ust_sinir_yuzde": oran(set()), "sn": round(time.time() - t)}
    json.dump({"sarkma": max(SARKMA), "teker": TEKER, "xodr": hashlib.sha1(h.xodr.encode()).hexdigest(), "yasak": sorted(yasak), "imkansiz": sorted(imkansiz), "ozet": oz}, open(_dosya(ad), "w"))
    print(oz, flush=True)
    return oz


@functools.lru_cache(maxsize=None)
def oku(ad):
    """-> yasak (tek hamle), imkansiz (manevrayla da olmaz), ulasilan parca maskesi (manevra dahil)"""
    from araclar.dar_sokak import ulasim
    if not os.path.exists(_dosya(ad)):
        hesapla(ad)
    d = json.load(open(_dosya(ad)))
    h = yolagi.harita()
    if d["xodr"] != hashlib.sha1(h.xodr.encode()).hexdigest():
        raise RuntimeError("erisim_%s.json baska haritaya ait; silip `python -m canli.erisim %s` calistirin" % (ad, ad))
    return set(d["yasak"]), set(d["imkansiz"]), ulasim(h, set(d["imkansiz"])), d["ozet"]


if __name__ == "__main__":
    for q in sys.argv[1:] or list(ARAC):
        hesapla(q)
