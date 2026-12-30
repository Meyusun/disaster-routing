"""Rota mantigi, kucuk yapay agda (goruntu ve model gerekmez)."""
import types

import numpy as np

from canli import model as M, rota as R


class SahteAg:
    """Uc duz serit: 0 -> 1 -> 2 (uzun yol 0 -> 3 -> 2)."""

    def __init__(self):
        P = lambda no, xy, sonra: types.SimpleNamespace(no=no, xy=np.array(xy, float), s=np.r_[0, np.cumsum(np.hypot(*np.diff(np.array(xy, float), axis=0).T))], uz=float(np.hypot(*np.diff(np.array(xy, float), axis=0).T).sum()), sonra=sonra, kavsak=False)
        duz = lambda a, b, y: [(x, y) for x in np.linspace(a, b, 21)]
        self.h = types.SimpleNamespace(parcalar=[P(0, duz(0, 100, 0), [1, 3]), P(1, duz(100, 200, 0), [2]), P(2, duz(200, 300, 0), []), P(3, [(100, 0), (150, 80), (200, 0)], [2])])
        for p in self.h.parcalar:
            p.once = [q.no for q in self.h.parcalar if p.no in q.sonra]
        self.h.bul = lambda x, y, a=0, yari=1.5, kavsak=False: (0, 2) if x < 100 else (2, 18)
        self.h.karsi_serit = lambda *a, **k: None
        self.parca_yol = {0: np.zeros(21, int), 1: np.ones(21, int), 2: np.full(21, 2), 3: np.full(3, 3)}

    def girilir(self, arac):
        return None, None, set(), set(), {}


A_, B_ = [(10.0, 0.0, 0.0)], [(290.0, 0.0, 0.0)]


def test_acikken_kisa_yol():
    r = R.rota_bul(SahteAg(), "tir", A_, B_, {}, {})
    assert r["parcalar"] == [0, 1, 2] and r["yollar"] == [0, 1, 2]


def test_kapali_yol_rotaya_girmez():
    r = R.rota_bul(SahteAg(), "tir", A_, B_, {1: [5]}, {})
    assert r["parcalar"] == [0, 3, 2]


def test_hepsi_kapaliysa_rota_uydurulmaz():
    assert R.rota_bul(SahteAg(), "tir", A_, B_, {1: [5], 3: [1]}, {}) is None


def test_belirsiz_yol_pahali():
    assert R.rota_bul(SahteAg(), "tir", A_, B_, {}, {1: 5.0})["parcalar"] == [0, 3, 2]


def test_cizilen_rota_surucunun_surecegi_rotadir():
    """Surucu ince planda baska yoldan gidecekse o cizilir; cikamiyorsa rota verilmez."""
    ag = SahteAg()
    baska = {"parcalar": [0, 3, 2], "bas": 2, "son": 18, "uz": 400.0}
    assert R.rota_bul(ag, "tir", A_, B_, {}, {}, lambda a, b: baska)["parcalar"] == [0, 3, 2]
    assert R.rota_bul(ag, "tir", A_, B_, {}, {}, lambda a, b: None) is None


def test_hedefler_surucununkiyle_ayni():
    import inspect
    assert "s.hedefler(*B_[0])" in inspect.getsource(R.rota_bul)


def _goruntu():
    H = W = M.KARO + M.ADIM                                  # 2 x 2 kare
    k = np.zeros((H, W), np.int32)
    k[10:40, 10:40] = 1                                     # yalniz ilk kare
    k[950:1000, 950:1000] = 2                               # dort karenin ortustugu yer
    from scipy import ndimage
    G = types.SimpleNamespace(rgb=np.zeros((H, W, 3), np.uint8), kimlik=k, n=2, H=H, W=W, R=[0, M.ADIM], C=[0, M.ADIM], tam=np.array([True, True]), dilim=ndimage.find_objects(k, max_label=2))
    G.kareler = [(i, j) for i in (0, 1) for j in (0, 1)]
    G.kare_bina = M.kare_binalari(G)
    return G


def test_sonuc_kare_sirasina_bagli_degil():
    """L bicimli bina: sinir kutusu dort kareye degiyor, pikselleri yalniz ucune. Hangi kare son biterse bitsin hesaplanmali."""
    import itertools
    G = _goruntu()
    G.kimlik[G.kimlik == 2] = 0
    G.kimlik[880:910, 880:960] = 2                          # ust kol (iki kare)
    G.kimlik[880:1100, 860:890] = 2                         # sol kol
    from scipy import ndimage
    G.dilim = ndimage.find_objects(G.kimlik, max_label=2)
    G.kare_bina = M.kare_binalari(G)
    P = []
    for sira in itertools.permutations(G.kareler):
        T = M.Tarama(G)
        for i, j in sira:
            T.isle(i, j, lambda x, v=0.1 + 0.2 * i + 0.3 * j: np.full(x.shape[:2], v, np.float32))
        P.append(T.p.copy())
    P = np.array(P)
    assert not np.isnan(P).any() and np.ptp(P, axis=0).max() < 1e-6


def test_bina_ancak_butun_kareleri_taraninca_kesinlesir():
    G, n = _goruntu(), [0]

    def f(x):
        n[0] += 1
        return np.full(x.shape[:2], 0.2 * n[0], np.float32)
    T = M.Tarama(G)
    assert T.isle(0, 0, f) == [0] and np.isnan(T.p[1])
    assert T.isle(0, 1, f) == [] and T.isle(1, 0, f) == []
    assert T.isle(1, 1, f) == [1]
    assert abs(T.p[0] - 0.2) < 1e-6 and abs(T.p[1] - 0.5) < 1e-6      # (0,2+0,4+0,6+0,8)/4
    assert T.isle(1, 1, f) == [] and n[0] == 4              # ayni kare iki kez sayilmaz


def test_yeni_tarama_bostan_baslar():
    G = _goruntu()
    a = M.Tarama(G)
    a.isle(0, 0, lambda x: np.ones(x.shape[:2], np.float32))
    b = M.Tarama(G)
    assert not b.yapilan and np.isnan(b.p).all() and b.top.max() == 0


def test_taranmamis_yol_bilinmiyor_sayilir():
    ag = types.SimpleNamespace(yollar=[{"kenarlar": []}] * 3, bina=[], disarida=np.array([False, False, True]), yol_kare=[{(0, 0)}, {(0, 0), (0, 1)}, {(0, 0)}])
    H = R.Hasar(ag, np.array([np.nan]), {(0, 0)})
    assert H.bilinen.tolist() == [True, False, False] and not H.kapali.any()
