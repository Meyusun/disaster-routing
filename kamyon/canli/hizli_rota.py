"""beyin.rota.RotaServisi'nin buyuk haritada hizli hali. SONUC AYNIDIR (canli/tests/test_hizli_rota.py); beyin/ degismez.

Surucu geri cikarken ayni soruyu onlarca yerden sorar; 3 km'lik agda (29 bin parca) yol yoksa her soru butun agi gezer. Burada:
  1. hedefe ulasabilen parcalar bir kez geriye dogru bulunur; baslangic bunlarda degilse A* hic calismaz (cevap yine None),
  2. A* yalniz bu parcalarda arar (oteki parcalar zaten hedefe goturmez; en kisa yol degismez),
  3. ayni soru ayni durumda ikinci kez sorulursa cevap saklanandan verilir.
"""
from beyin.rota import RotaServisi


class HizliRota(RotaServisi):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self._ulas, self._cevap = {}, {}

    def _durum(self):
        """Kapali liste yalniz buyur; yasak ve ceza yer degistirebilir (surucu gecici olarak degistirip geri koyar)."""
        t = getattr(self, "tercih", None)
        return hash((frozenset(self.yasak), t)), len(self.kapali), sum(len(q) for q in self.kapali.values()), hash(frozenset(self.ceza.items()))

    def _ulasanlar(self, hed, dur):
        """Basindan girilince hedefe goturen parcalar."""
        k = dur[:3], hed
        if k not in self._ulas:
            P, S = self.h.parcalar, set()
            yig = [p for p, i in hed if i > 0 and self.gecilir(p, None, i)]
            while yig:
                p = yig.pop()
                if p in S:
                    continue
                S.add(p)
                if p in self.yasak:                         # buraya girilemez: oncekiler buradan gecemez
                    continue
                yig += [q for q in P[p].once if q not in S and self.gecilir(q)]
            if len(self._ulas) > 60:
                self._ulas.clear()
            self._ulas[k] = S
        return self._ulas[k]

    def rota(self, bas, hedefler):
        hed = tuple((int(p), int(i)) for p, i in hedefler)
        bas = int(bas[0]), int(bas[1])
        dur = self._durum()
        k = bas, hed, dur
        if k in self._cevap:
            r = self._cevap[k]
            return dict(r, parcalar=list(r["parcalar"])) if r else None
        S = self._ulasanlar(hed, dur)
        P = self.h.parcalar
        if not any(p == bas[0] and i > bas[1] for p, i in hed) and not any(q in S and q not in self.yasak for q in P[bas[0]].sonra):
            r = None
        else:
            asil = self.yasak
            try:
                self.yasak = _Suzgec(asil, S, getattr(self, "tercih", None))
                r = super().rota(bas, list(hed))
            finally:
                self.yasak = asil
        if len(self._cevap) > 4000:
            self._cevap.clear()
        self._cevap[k] = r
        return dict(r, parcalar=list(r["parcalar"])) if r else None


class _Suzgec:
    """`q in yasak`: gercekten yasak ya da hedefe goturmeyen (ya da istenen rotada olmayan) parca."""

    def __init__(self, yasak, ulasan, tercih=None):
        self.y, self.u, self.t = yasak, ulasan, tercih

    def __contains__(self, q):
        return q in self.y or q not in self.u or (self.t is not None and q not in self.t)


class AracRota(HizliRota):
    """Aracin rotasi (yalniz canli/): dar kavsakta her ileri-geri manevra `manevra_m` metre ek yol sayilir. Sayfa ve surucu AYNI sinifi kullanir.

    dar      tek hamlede donulemeyen, manevrayla donulen baglantilar (geometri; hasar ya da 3B bilgisi yok)
    tercih   verilirse rota yalniz bu parcalardan gecer (surucu once cizilen rotayi dener)
    son      son verilen rota
    poz      tirin pozu (surucu kendi yerinden sorarken): kavsakta ust uste binen baglantilar da denenir
    """
    poz = None

    def __init__(self, h, yasak, imkansiz, manevra_m):
        super().__init__(h, None, set(yasak))
        self.dar, self.manevra_m, self.tercih, self.son = set(yasak) - set(imkansiz), float(manevra_m), None, None

    def rota(self, bas, hedefler):
        asil = self.ceza
        try:
            P = self.h.parcalar
            self.ceza = {**asil, **{q: 1.0 + self.manevra_m / max(P[q].uz, 1.0) for q in self.dar}}
            self.son = super().rota(bas, hedefler)
            if self.poz is not None and (self.son is None or P[int(bas[0])].kavsak):
                self.son = self._es_rota(bas, hedefler, self.son)
        finally:
            self.ceza = asil
        return self.son

    def _es_rota(self, bas, hedefler, r):
        """Kavsakta baglantilar ust uste biner: en yakin olani tirin girdigi olmayabilir ve oradan hedefe yol cikmaz. Tirin uzerinde ve yonunde olan oteki baglantilar da denenir."""
        import math
        import numpy as np
        h, (x, y, a) = self.h, self.poz
        ix = np.array(h.agac.query_ball_point((x, y), 2.5), dtype=int)
        bedel = lambda d, da: 8.0 * d + 100.0 * max(0.0, da - 0.1)      # tirin yonunden ayri baslayan rota oradan surulemez
        P = h.parcalar[int(bas[0])]
        fark = abs(math.remainder(float(P.aci[int(bas[1])]) - a, 2 * math.pi))
        en, en_m = r, r["uz"] + bedel(float(np.hypot(*(P.xy[int(bas[1])] - (x, y)))), fark) if r else 1e18
        if len(ix):
            d, da = np.hypot(*(h.N[ix] - (x, y)).T), np.abs(np.remainder(h.Naci[ix] - a + math.pi, 2 * math.pi) - math.pi)
            for p in set(h.Np[ix].tolist()) - {int(bas[0])}:
                k = np.nonzero((h.Np[ix] == p) & (da < 0.6))[0]
                if not len(k):
                    continue
                k = k[d[k].argmin()]
                q = super().rota((int(p), int(h.Ni[ix[k]])), hedefler)
                if q is not None and q["uz"] + bedel(d[k], da[k]) < en_m:
                    en, en_m = q, q["uz"] + bedel(d[k], da[k])
        return en

    def manevra_say(self, r):
        return sum(p in self.dar for p in r["parcalar"][1:])

    def yollar(self, r):
        """Gecilen yollarin sirasi (kavsak ici haric, OpenDRIVE yol numarasi): iki rota ayni mi diye bakmak icin."""
        L = []
        for p in r["parcalar"]:
            q = self.h.parcalar[p]
            if not q.kavsak and (not L or L[-1] != q.anahtar[0]):
                L.append(q.anahtar[0])
        return L
