"""Alcak engel on islemesi: egilen duzlemin urettigi hayalet gider, gercek cisim kalir."""
import numpy as np
import pytest

pytest.importorskip("carla")
from canli.carla_sim import CanliSim, yol_duzeyi
from sim_carla.sim import CarlaSim
from types import SimpleNamespace


def _sahne(cisim=False, zemin=-0.09):
    """Kaldirimsiz T kavsagi: burnun onunde yol, 9 m ileride capraz biten yol ve 9 cm alcak zemin. Istenirse solda yatan insan (30 cm)."""
    r = np.random.default_rng(0)
    P = r.uniform((0, -7), (24, 7), (9000, 2))
    z = np.where(P[:, 0] + 0.8 * P[:, 1] > 9.0, zemin, 0.0) + r.normal(0, 0.006, len(P))
    if cisim:
        m = (np.abs(P[:, 0] - 11) < 0.9) & (np.abs(P[:, 1] + 4.5) < 0.25)
        z = np.where(m, 0.30, z)
    s = SimpleNamespace(x=0.0, y=0.0, aci=0.0, arac=SimpleNamespace(on=6.07))
    return s, np.c_[P[:, 0], -P[:, 1], z], z


def test_duzlem_egilince_hayalet_yok():
    """29 Aralik'ta CARLA'da gorulen durum: duz asfaltin 5 x 7 m'lik yamasi, egik duzlemden 12-17 cm yuksek cikiyor."""
    s, D, z = _sahne()
    X, Y = D[:, 0], -D[:, 1]
    m = (X > 6) & (X < 7.8) & (np.abs(Y) < 1)
    A = np.c_[X[m], Y[m], 0.12 + 0.015 * (X[m] - 6)]
    assert m.sum() > 50 and np.abs(z[m]).max() < 0.03
    assert not len(yol_duzeyi(X, Y, z, A))


def test_gercek_cisim_kalir():
    s, D, z = _sahne(cisim=True)
    B = yol_duzeyi(D[:, 0], -D[:, 1], z, CarlaSim._alcak(s, D, z))
    assert len(B) >= 5 and np.hypot(*(B[:, :2] - (11, -4.5)).T).max() < 1.0 and B[:, 2].min() > 0.15


def test_yalniz_alcak_duzey_ve_lidar_yeri_degisir():
    assert [k for k, v in vars(CanliSim).items() if callable(v)] == ["__init__", "_iki_lidar", "_oku", "_alcak"]


class _Aktor:
    def __init__(self, tur, yer=None, oz=None):
        self.tur, self.yer, self.oz, self.dinle, self.durdu, self.silindi = tur, yer, oz, None, False, False

    def listen(self, f): self.dinle = f
    def stop(self): self.durdu = True
    def destroy(self): self.silindi = True


class _Dunya:
    """Yalniz lidar kurulumunu izleyen sahte dunya."""
    def __init__(self): self.konan, self.tik = [], 0
    def get_blueprint_library(self): return self
    def find(self, ad):
        import types
        oz = {}
        return types.SimpleNamespace(id=ad, oz=oz, set_attribute=oz.__setitem__)
    def spawn_actor(self, b, t, attach_to=None):
        a = _Aktor(b.id, (t.location.x, t.location.z), dict(b.oz))
        self.konan.append(a)
        return a
    def tick(self): self.tik += 1
    def get_snapshot(self):
        import types
        return types.SimpleNamespace(timestamp=types.SimpleNamespace(elapsed_seconds=1.0))


def _kur(monkeypatch, kamyon):
    import types
    from canli import carla_sim as C
    eski, w = _Aktor("tavan"), _Dunya()

    def ust(self, w, *a, **k):
        self.w, self.lidar, self.aktor = w, eski, [eski]
        self.v = types.SimpleNamespace(bounding_box=types.SimpleNamespace(location=types.SimpleNamespace(x=0.0), extent=types.SimpleNamespace(x=2.6)))
    monkeypatch.setattr(C.CarlaSim, "__init__", ust)
    return eski, w, C.CanliSim(w, 0, 0, 0, kamyon=kamyon)


def test_kucuk_aracta_tavan_onunu_golgelemez(monkeypatch):
    """Gelistirme tohumu 30: tavandaki tek lidar burnun onunu gormuyordu, yatan insana carpti."""
    from sim_carla import sim as S
    eski, w, s = _kur(monkeypatch, S.KAMYON)
    assert eski.durdu and eski.silindi and eski not in s.aktor
    on, arka = w.konan
    assert on.yer[0] > 2.6 and arka.yer[0] < -2.6 and on.yer[1] == arka.yer[1] == 2.0
    assert on.oz["channels"] == "64" and arka.oz["channels"] == "32"
    assert s.pay == (0.6, 0.2)
    assert len(s.taramalar) == 2 and all(a in s.aktor for a in (on, arka)) and all(a.dinle for a in (on, arka))


def test_buyuk_tirin_lidarlari_degismez(monkeypatch):
    from sim_carla import sim as S
    eski, w, s = _kur(monkeypatch, S.BUYUK)
    assert not eski.durdu and not w.konan


def _duzey(monkeypatch, medyan, zemin, n=600):
    from canli import carla_sim as C
    s = object.__new__(C.CanliSim)
    s.yol_dunya, s.yol_dz, s.yol_n = None, 0.005, 0

    def ust(self):                                           # CarlaSim'in izleme kurali: taramada en cok 0,4 mm
        self.yol_n += 1
        if self.yol_n > 10:
            self.yol_dz += 0.02 * float(np.clip(medyan - self.yol_dz, -0.02, 0.02))
    monkeypatch.setattr(C.CarlaSim, "_oku", ust)
    for i in range(n):
        s.zemin_z = 0.0 if i < 20 else zemin
        s._oku()
    return s.yol_dz


def test_yol_duzeyi_yol_disina_bakarken_kaymaz(monkeypatch):
    """Gelistirme tohumu 32: T kavsaginda 40 sn bekleyen arac, 9 cm alcaktaki zemini yol sanip bos asfalti engel gordu."""
    assert abs(_duzey(monkeypatch, -0.09, 0.0) - 0.005) < 0.001


def test_arac_alcalinca_yol_yuksek_gorunmez(monkeypatch):
    """Gelistirme tohumu 66: tekeri yoldan inen tir 6 cm alcaldi; yol ona gore 6 cm yukaridadir ve hemen oyle sayilmali."""
    assert abs(_duzey(monkeypatch, -0.03, -0.06, 25) - 0.065) < 0.001
