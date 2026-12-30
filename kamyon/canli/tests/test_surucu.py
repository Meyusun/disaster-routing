"""CanliBeyin, T5'ten yalniz manevra izninde (daha siki) ve ROTA SECIMINDE ayrilir; algi, fren, yaya ve gecis kurallari T5'in kendisidir."""
import inspect

import numpy as np
import pytest

from beyin.karar import Beyin
from canli.surucu import GERI_EN_COK, SARKMA, CanliBeyin


def test_yalniz_rota_ve_manevra_yontemleri_degisir():
    degisen = {k for k, v in vars(CanliBeyin).items() if inspect.isfunction(v) and hasattr(Beyin, k)}
    assert degisen == {"_manevra_ara", "_zor_yol_dene", "_ana_yol", "_ana_yol_ara", "_zor_yol", "_geri_plan", "_geri_izi", "_yumusat", "_manevra_gecis", "_yeni_rota", "_zor_basla"}


def test_manevra_beyindekiyle_ayni_yalniz_izin_siki():
    """Kaynak karsilastirmasi: beyin/ degisirse ya da burada baska sey oynanirsa yakalanir."""
    a, b = inspect.getsource(Beyin._manevra_ara), inspect.getsource(CanliBeyin._manevra_ara)
    assert "govde_izin=0.6" in a and "govde_izin=izin + TEKER" in b and "tasma=-TEKER" in b and max(SARKMA) < 0.5 < 0.6
    for p in ("gecit=self.ayar.gecit, yol_engel=self.algi.engel, poz=poz", "(e > 0.15) & (u < ", "< 0.05)]", "yanal_tol=0.4, yon_tol=math.radians(8)"):
        assert p in a and p in b, p


class _Servis:
    son = {"uz": 0.0}


def _beyin(acik, uz=lambda d: 0.0):
    """acik(d): izin d metre gerisinde dar kavsakli cikis var mi? uz(d): oradan sonraki yol (m)"""
    b = CanliBeyin.__new__(CanliBeyin)
    b.zor_geri, b.sonraki, b.durum, b.L, b.imkansiz, b.zor_q = False, 1, "BAK", [], {7}, 3

    def zor(p):
        b.imkansiz.add(100 + int(-p[0]))                    # T5: yapilamayan manevra "imkansiz"a yazilir
        b.zor_rota = {"uz": uz(-p[0])}
        return ("yol",) if acik(-p[0]) else None
    b._zor_yol = zor
    b._geri_yolu, b._yol_ver, b._not = (lambda G: G), (lambda y, geri=False: b.L.append((len(y), geri))), (lambda *a, **k: None)
    b._zor_basla = lambda g, z: b.L.append("hemen")
    return b


def _iz(uz):
    s = np.arange(0, uz + 0.1, 0.5)
    return np.c_[-s, s * 0, s * 0], s


class g:
    t = 0.0


def test_uzun_blokta_geriden_cikis_bulunur():
    G, s = _iz(200)
    b = _beyin(lambda d: d >= 100)
    assert b._zor_yol_dene(g, G, s) and b.durum == "GERI" and b.zor_geri and abs(b.L[0][0] * 0.5 - 105) < 6 and b.L[0][1]


def test_kisa_blokta_birkac_metre_geri_cekilir():
    """Kavsaga 7 m kala manevra sigmiyor, 5 m geriden sigiyor: geri git; buradan uzun yola sapma."""
    G, s = _iz(12)
    b = _beyin(lambda d: True, lambda d: 900.0 if d < 4 else 300.0)
    assert b._zor_yol_dene(g, G, s) and b.durum == "GERI" and abs(b.L[0][0] * 0.5 - 5) < 1
    b = _beyin(lambda d: True, lambda d: 300.0)
    assert b._zor_yol_dene(g, G, s) and b.L == ["hemen"]


def test_basarisiz_denemeler_yolu_kalici_kapatmaz():
    G, s = _iz(200)
    b = _beyin(lambda d: d >= 100)
    b._zor_yol_dene(g, G, s)
    assert len(b.imkansiz) == 2                             # {7} + yalniz tutan denemenin ogrendigi
    b = _beyin(lambda d: False)
    assert not b._zor_yol_dene(g, G, s) and b.imkansiz == {7}


def test_tek_yerden_tutmayan_arama_donusu_kapatmaz(monkeypatch):
    """Plandan 20 cm ayri yerde durunca arama tutmayabilir; donus kalici "yapilamaz" olursa tir bir daha hic deneyemiyordu."""
    b = CanliBeyin.__new__(CanliBeyin)
    b.servis, b.zor_bag, b.imkansiz = _Servis(), set(), {7}
    b.servis.dar = set()
    monkeypatch.setattr(Beyin, "_zor_yol", lambda self, p, tur=8: (self.imkansiz.add(99), "plan" if p == "olur" else None)[1])
    assert b._zor_yol("olmaz") is None and b.imkansiz == {7}
    assert b._zor_yol("olur") == "plan" and b.imkansiz == {7, 99}


def test_sonsuza_kadar_geri_cekilmez():
    from canli.surucu import GERI_ART_ARDA
    G, s = _iz(200)
    b = _beyin(lambda d: d >= 100)
    assert [b._zor_yol_dene(g, G, s) for _ in range(GERI_ART_ARDA + 1)] == [True] * GERI_ART_ARDA + [False]


def test_cikis_yoksa_ya_da_cok_uzaksa_yok_der():
    G, s = _iz(400)
    assert not _beyin(lambda d: False)._zor_yol_dene(g, G, s)
    assert not _beyin(lambda d: d > GERI_EN_COK + 1)._zor_yol_dene(g, G, s)


# ---------------------------------------------------------------- manevra cezasi ve ortak ilk plan (kucuk yapay ag)
def _ag():
    """0 -> 1(dar) -> 2 : 220 m, bir manevra.   0 -> 3 -> 2 : 420 m, manevrasiz."""
    import types
    P = []
    for no, xy, sonra, kav in ((0, [(0, 0), (100, 0)], [1, 3], False), (1, [(100, 0), (120, 0)], [2], True), (2, [(120, 0), (220, 0)], [], False), (3, [(100, 0), (110, 109.5), (120, 0)], [2], False)):
        xy = np.vstack([np.linspace(a, b, 11) for a, b in zip(np.array(xy, float), np.array(xy, float)[1:])])
        t = np.diff(xy, axis=0, append=xy[-1:] + (xy[-1:] - xy[-2:-1]))
        P.append(types.SimpleNamespace(no=no, xy=xy, sonra=sonra, kavsak=kav, anahtar=(no, 0, 0), aci=np.arctan2(t[:, 1], t[:, 0]), s=np.r_[0, np.cumsum(np.hypot(*np.diff(xy, axis=0).T))]))
    for p in P:
        p.uz, p.once = float(p.s[-1]), [q.no for q in P if p.no in q.sonra]
    return types.SimpleNamespace(parcalar=P)


@pytest.mark.parametrize("ceza,beklenen", [(80, [0, 1, 2]), (400, [0, 3, 2])])
def test_manevra_ek_yol_gibi_sayilir(ceza, beklenen):
    from canli.hizli_rota import AracRota
    s = AracRota(_ag(), {1}, set(), ceza)
    s.yasak = set()
    r = s.rota((0, 2), [(2, 8)])
    assert r["parcalar"] == beklenen and s.manevra_say(r) == (1 in beklenen) and s.ceza == {}
    s.yasak = {1}
    assert s.rota((0, 2), [(2, 8)])["parcalar"] == [0, 3, 2]      # manevrasiz aramada dar kavsak yine yasak


def test_tercih_edilen_rotanin_disina_cikilmaz():
    from canli.hizli_rota import AracRota
    s = AracRota(_ag(), set(), set(), 80)
    assert s.rota((0, 2), [(2, 8)])["parcalar"] == [0, 1, 2]
    s.tercih = frozenset([0, 3, 2])
    assert s.rota((0, 2), [(2, 8)])["parcalar"] == [0, 3, 2]
    s.tercih = frozenset([0, 2])
    assert s.rota((0, 2), [(2, 8)]) is None
    s.tercih = None
    assert s.rota((0, 2), [(2, 8)])["parcalar"] == [0, 1, 2]


def test_sayfa_ve_tir_ayni_ilk_plani_kullanir():
    from canli import rota, surus
    assert ".ilk_plan(a)" in inspect.getsource(rota.surucu_plani)
    assert "self.ilk_plan(p)" in inspect.getsource(CanliBeyin._ilk_karar)
    for k in (inspect.getsource(rota.servis), inspect.getsource(surus.Surus._surucu)):
        assert "AracRota(" in k and "MANEVRA_M)" in k


def test_tirin_yonunde_baslamayan_plan_reddedilir(monkeypatch):
    from beyin import yol as Y
    s = np.arange(0, 20, 0.25)
    b = CanliBeyin.__new__(CanliBeyin)
    yol = lambda a: Y.Yol(np.c_[s * np.cos(a), s * np.sin(a)], np.full(len(s), a), s * 0, s)
    monkeypatch.setattr(Beyin, "_yumusat", lambda self, ref, a, *k, **q: (yol(1.0), None))
    assert b._yumusat(None, 1.02)[0] is not None and b._yumusat(None, 1.0 + 2 * np.pi)[0] is not None
    y, den = b._yumusat(None, 0.0)
    assert y is None and den["kotu"] == [0.0]


def test_plan_yoksa_a_kaydirma_isaretlenir():
    b = CanliBeyin.__new__(CanliBeyin)
    b.durum, b.L = "BASLA", []
    b._ilk_karar, b._not = (lambda g: None), (lambda *a, **k: None)
    b._geri_plan(g)
    assert b.ilk_yok and b.durum == "YOL_YOK"
