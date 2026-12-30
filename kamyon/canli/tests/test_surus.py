"""Surus sureci: A'yi kaydirma, rota degisim nedeni, bekleme sirasinda saatin ve tirin durmasi (CARLA gerekmez)."""
import inspect
import types

import numpy as np
import pytest

pytest.importorskip("carla")
from canli import surus as S

N = types.SimpleNamespace


@pytest.fixture
def s(monkeypatch):
    """Duz, 100 m'lik tek serit; A 40. metrede."""
    from canli import yolagi
    xy = np.c_[np.arange(0, 101.0), np.zeros(101)]
    p = N(xy=xy, s=xy[:, 0], uz=100.0, aci=np.zeros(101))
    h = N(parcalar=[p], bul=lambda x, y, a, **k: (0, int(round(x))))
    monkeypatch.setattr(yolagi, "harita", lambda: h)
    q = S.Surus(lambda d: q.L.append(d))
    q.L, q.dene = [], []

    def surucu(d, arac):
        def ilk(poz):
            q.dene.append(poz[0])
            return ("ana", (None, {"parcalar": [0]})) if q.olur(poz) else None
        return N(ilk_plan=ilk)
    q._surucu, q.olur = surucu, lambda poz: True
    return q


ARAC = N(arka=1.8, on=6.1)
D = {"A0": (40.0, 0.0, 0.0), "arac": "tir"}


def test_a_ayni_yolda_ileri_geri_kayar(s):
    den, L = set(), []
    for _ in range(4):
        y = s._kaydir(D, ARAC, den, lambda poz: False)
        L.append((y[0][0], y[1]))
    assert L == [(50.0, 10.0), (30.0, -10.0), (60.0, 20.0), (20.0, -20.0)]      # her cagri yeni bir yer
    assert S.KAYDIR_EN_COK == 3


def test_a_plan_cikmayan_ya_da_enkazli_yere_kaymaz(s):
    s.olur = lambda poz: poz[0] < 40
    assert s._kaydir(D, ARAC, set(), lambda poz: False)[0][0] == 30.0
    assert s._kaydir(D, ARAC, set(), lambda poz: poz[0] == 30.0)[0][0] == 20.0
    s.olur = lambda poz: False
    assert s._kaydir(D, ARAC, set(), lambda poz: False) is None


def test_a_serit_disina_kaymaz(s):
    y = s._kaydir({**D, "A0": (90.0, 0.0, 0.0)}, ARAC, set(), lambda poz: False)
    assert y[0][0] == 80.0 and y[1] == -10.0                # 100 m'de serit bitiyor: ileri kayamaz


def test_rota_degisince_neden_yazilir_ayni_rotada_yazilmaz(s):
    s.degisen = []
    r = {"parcalar": [1, 2, 3]}
    b = N(son_rota=r, rota_no=1, rota_neden=None, servis=N(cizgi=lambda r: (np.c_[np.arange(9.0), np.zeros(9)], None), yollar=lambda r: r["parcalar"], bildirimler=[], manevra_say=lambda r: 2))
    son, sim = {"cizilen": [0, 1, 2, 3]}, N(t=5.0)
    s._rota_degisti(sim, b, son)                            # cizilenin kalani: ayni rota
    assert not s.degisen and not s.L
    b.son_rota, b.rota_neden = {"parcalar": [1, 9, 3]}, "ilk dönüş sığmıyor"
    s._rota_degisti(sim, b, son)
    assert s.L[-1]["t"] == "yeni_rota" and s.L[-1]["neden"] == "ilk dönüş sığmıyor" and s.L[-1]["manevra"] == 2
    b.son_rota, b.rota_no, b.servis.bildirimler = {"parcalar": [7, 3]}, 2, [1]
    s._rota_degisti(sim, b, son)
    assert "bildirildi" in s.L[-1]["neden"] and len(s.degisen) == 2


def test_beklemede_tir_frende_ve_surucunun_saati_durur():
    """Duraklatma adimi: fren + el freni, insanlar donuk; surucunun saati (sim.adim_no) yalniz sim.uygula ile ilerler."""
    k = inspect.getsource(S.Surus._yolculuk)
    a = k[k.index("def dur_adimi()"):k.index("def durakla(f)")]
    assert "brake=1.0, hand_brake=True" in a and "ins.dondur()" in a and "w.tick()" in a
    assert "adim_no" not in a.split('"""')[2] and "asil(" not in a
    y = k[k.index('if son["yukle"]:'):k.index("ins.ilerle(sim)")]
    assert "abs(sim.hiz) < 0.03" in y and y.index("abs(sim.hiz)") < y.index("self.sahne.yukle")      # once dur, sonra yukle


def test_sure_yuklemeden_sonra_baslar():
    k = inspect.getsource(S.Surus._yolculuk)
    assert k.index("range(OTURMA)") < k.index('self.durum("Sürüyor")') < k.index("r = kos(sim, b")
    assert S.OTURMA >= 10
