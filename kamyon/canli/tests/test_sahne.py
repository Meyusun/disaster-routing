"""Rota cevresi yola cikmadan butunuyle yuklenir; sahne dunyayi kendiliginden ilerletmez (29 Aralik'ta suruste fazladan adim surucunun konumunu bozmustu)."""
import types

import numpy as np
import pytest

pytest.importorskip("carla")
from canli import sahne as SA


class Dunya:
    def __init__(self):
        self.ad, self.bekleyen, self.boyanan, self.adim, self.ayar = [], [], [], 0, types.SimpleNamespace(max_culling_distance=0.0)

    def tick(self):
        self.adim += 1
        self.ad += self.bekleyen
        self.bekleyen = []

    def get_names_of_all_objects(self):
        return list(self.ad)

    def apply_color_texture_to_object(self, z, m, t):
        self.boyanan.append((z, t))

    def get_settings(self):
        return types.SimpleNamespace(**vars(self.ayar))

    def apply_settings(self, q):
        self.ayar = q


@pytest.fixture
def sahne(monkeypatch):
    w, no = Dunya(), [9000]
    w.konan, w.silinen = {}, []

    def koy(K, adim):
        assert adim is False, "toplu komut dunyayi ilerletmemeli"
        R = []
        for k in K:
            if isinstance(k, tuple):                        # DestroyActor yerine
                w.silinen.append(k[1])
                R.append(types.SimpleNamespace(error="", actor_id=0))
                continue
            no[0] -= 4                                      # CARLA: her yeni nesne daha kucuk numara alir
            w.bekleyen.append("%s_%d" % (k[0], no[0]))
            w.konan[w.bekleyen[-1]] = k
            R.append(types.SimpleNamespace(error="", actor_id=no[0]))
        return R
    c = types.SimpleNamespace(apply_batch_sync=koy)
    monkeypatch.setattr(SA.SH, "_mesh", lambda bl, yol, x, y, *a, **k: ["levha" if yol == SA.SH.ZEMIN else "parca", x, y])
    monkeypatch.setattr(SA.carla.command, "DestroyActor", lambda a: ("sil", a))
    s = SA.Sahne.__new__(SA.Sahne)
    s.c, s.w, s.bl, s.doku, s.var, s.lev, s.hiz, s.suruste = c, w, None, {}, {}, {}, None, 0
    s.havuz = SA.ThreadPoolExecutor(1)
    s._doku_yap = lambda k: ("doku", k)
    r = np.random.default_rng(0)
    s.P = [("x", 1.0, float(a), float(b), 0.0, 0.0, 0.0, 0.0) for a, b in r.uniform(-900, 900, (1500, 2))]
    s.xy, s.nb = np.array([q[2:4] for q in s.P]), len(s.P)
    return s, w


ROTA = np.array([(-300.0, 0.0), (300.0, 0.0), (300.0, 400.0)])


def _uzak(s, xy):
    from shapely import points
    from shapely.geometry import LineString
    return LineString(xy).distance(points(s.xy))


def test_rotanin_butun_cevresi_yuklenir(sahne):
    s, w = sahne
    Y = []
    s.yukle(ROTA, w.tick, Y.append)
    d = _uzak(s, ROTA)
    assert set(np.nonzero(d < SA.YAKIN - 0.1)[0]) <= set(s.var) and all(d[i] < SA.YAKIN + 3 for i in s.var)      # 5 m'lik ornekleme payi
    assert Y[0] == 0.0 and abs(Y[-1] - 1.0) < 1e-9 and Y == sorted(Y)
    assert s.eksik(ROTA) == ([], []) and s.yukle(ROTA, w.tick) == 0
    for x, y in ((-300, 0), (0, 120), (300, 400), (300 + 200, 200)):      # zemin de her yerde var
        assert any(abs(a * SA.GX - x) <= SA.EX and abs(b * SA.GY - y) <= SA.EY for a, b in s.lev)


def test_dunyayi_yalniz_verilen_adim_ilerletir(sahne):
    s, w = sahne
    n = [0]

    def adim():
        n[0] += 1
        w.tick()
    s.yukle(ROTA, adim)
    assert w.adim == n[0] > 0


def test_her_levha_kendi_dokusunu_alir_ve_binalar_boyanmaz(sahne):
    s, w = sahne
    s.yukle(ROTA, w.tick)
    assert len(w.boyanan) == len(s.lev) > 10 and all(z.startswith("levha") for z, _ in w.boyanan)
    for z, (_, k) in w.boyanan:
        assert w.konan[z][1:] == [k[0] * SA.GX, k[1] * SA.GY]


def test_yuklemeden_sonra_uzak_cizim_yenilenir(sahne):
    s, w = sahne
    s.yukle(ROTA, w.tick)
    a = w.ayar.max_culling_distance
    s.yukle(ROTA + (0, 500), w.tick)
    assert min(a, w.ayar.max_culling_distance) >= 100000 and a != w.ayar.max_culling_distance      # CARLA ayari yalniz degisince uygular


def test_tir_giderken_konan_parca_sayilir(sahne):
    s, w = sahne
    s.hiz = lambda: 0.0
    s.yukle(ROTA, w.tick)
    assert s.suruste == 0
    s.hiz = lambda: 3.0
    n = s.yukle(ROTA + (0, 500), w.tick)
    assert s.suruste == n > 0


def test_bosalt_yalniz_yeni_rotaya_uzak_olani_siler(sahne):
    s, w = sahne
    s.yukle(ROTA, w.tick)
    once, yeni = dict(s.var), ROTA + (300, 0)
    s.bosalt(yeni)
    d = _uzak(s, yeni)
    assert all(i in s.var for i in once if d[i] < SA.YAKIN - 0.1) and all(d[i] < SA.YAKIN + 3 for i in s.var)
    assert len(w.silinen) >= len(once) - len(s.var) > 0


def test_yolculukta_hicbir_sey_silinmez():
    """bosalt() yalniz yolculuklar arasinda, tir konmadan cagrilir."""
    import inspect
    from canli import surus
    assert "sahne.bosalt" not in inspect.getsource(surus.Surus._yolculuk) and "DestroyActor" not in inspect.getsource(SA.Sahne.yukle)
    k = inspect.getsource(surus.Surus.kos)
    assert k.index("self.sahne.bosalt") < k.index("self.sahne.yukle(self.rota") < k.index("self._yolculuk(")


def test_hakem_kuplerin_gercek_sinirina_bakar():
    """Konan her kup poligonun icinde; hakemin izleri kuplerle birebir; 'kapali' enkazda tirin gececegi bosluk yok."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    p = np.array([(0, 0), (4, -0.5), (4.5, 7), (0.5, 7.2)], float)
    K, T = SA.yigin_plani(p, 3)
    assert len(K) == len(T) > 60 and all(Polygon(p).contains(t) for t in T)
    assert all(abs(t.centroid.x - k[2]) < 1e-6 and abs(t.area - k[1] ** 2) < 1e-6 for k, t in zip(K, T))
    U = unary_union(T)
    enine = [U.intersection(Polygon([(-1, y), (6, y), (6, y + 0.4), (-1, y + 0.4)])).is_empty for y in np.arange(0.6, 6.4, 0.4)]
    assert not any(enine)                                   # yol boyunca 40 cm'lik bos serit bile kalmiyor
    assert SA.yigin_plani(p, 3)[0] == K


def test_yatan_insan_yerde():
    """Zemin, insan konmadan ONCE olculur (sonra olculunce insan 1,8 m havada kaliyordu)."""
    import inspect
    from canli import surus
    k = inspect.getsource(surus.Insanlar.__init__)
    i = k.index('d["don"]')
    assert k.index("self._zemin(q)", i) < k.index("self._koy(ad, q, f)", i)


def test_yakin_liste_en_yakini_kacirmaz():
    from shapely.geometry import Point, box
    from canli.surus import YakinListe
    r = np.random.default_rng(1)
    L = [box(x, y, x + a, y + a) for x, y, a in np.c_[r.uniform(-500, 500, (600, 2)), r.uniform(0.3, 12, 600)]]
    for x, y in r.uniform(-500, 500, (60, 2)):
        Y, g = YakinListe(L, lambda: (x, y)), Point(x, y).buffer(4)
        en = min(g.distance(p) for p in L)
        yakin = min(g.distance(p) for p in Y)
        assert yakin == en if en < 25 else yakin >= 20
    assert len(YakinListe(L, lambda: (0, 0))) == 600 and list(YakinListe([], lambda: (0, 0))) == []
