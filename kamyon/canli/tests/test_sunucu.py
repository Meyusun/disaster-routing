"""Sunucu: yalniz bu bilgisayar, duzgun hata metinleri, engel bilgisinin rota tarafina gecmemesi (model ve CARLA gerekmez)."""
import threading
import types

import numpy as np
import pytest

from canli import sunucu as SU
from canli.surus_bagi import Surucu

ICERDE = [37.5800, 36.9328]


class Boru:
    def __init__(self):
        self.L = []

    def send(self, d):
        self.L.append(d)


@pytest.fixture
def kurulu():
    S = SU.Sistem()
    s = Surucu.__new__(Surucu)
    s.boru, s.kilit, s.olay, s.no, s.kare, s.kare_no, s.yeni = Boru(), threading.Lock(), [], 0, None, 0, threading.Condition()
    s.asama, s.hazir, s.surde, s.kip, s.tohum, s.son_rota = "3B şehir hazır", True, False, "rastgele", 1, None
    app = SU.uygulama(S, s)
    return S, s, app.test_client()


def _is(bitti=True):
    e = types.SimpleNamespace
    q = e(hazir=threading.Event(), tamam=threading.Event(), arac="tir", hasar=e(kapali=np.array([True, False])), sonuc={"xy": np.zeros((3, 2)), "A": (0, 0, 0), "B": (9, 9, 0), "kapali": {}, "ceza": {}})
    q.hazir.set()
    if bitti:
        q.tamam.set()
    return q


def test_baska_site_adiyla_gelen_istek_reddedilir(kurulu):
    c = kurulu[2]
    assert c.get("/api/bilgi", headers={"Host": "kotu.example"}).status_code == 403
    assert c.get("/api/bilgi", headers={"Host": "127.0.0.1:8780"}).status_code == 200


def test_form_ile_gonderim_reddedilir(kurulu):
    assert kurulu[2].post("/api/dur", data={"a": 1}).status_code == 415


def test_hazir_degilken_rota_istenirse_soyler(kurulu):
    r = kurulu[2].post("/api/rota", json={"arac": "tir", "a": ICERDE, "b": ICERDE})
    assert r.status_code == 400 and "hazır değil" in r.get_json()["hata"]


def test_alan_disi_ve_bozuk_nokta(kurulu):
    S, _, c = kurulu
    S.hazir.set()
    for a, m in (([41.0, 29.0], "dışında"), (["x", 1], "enlem"), (None, "enlem")):
        r = c.post("/api/rota", json={"arac": "tir", "a": a, "b": ICERDE})
        assert r.status_code == 400 and m in r.get_json()["hata"]
    assert c.post("/api/rota", json={"arac": "ucak", "a": ICERDE, "b": ICERDE}).status_code == 400


def test_rota_olmadan_surus_ve_engel_olmaz(kurulu):
    c = kurulu[2]
    for y in ("/api/surus", "/api/engel"):
        assert "rotayı" in c.post(y, json={}).get_json()["hata"]


def test_yasak_tohum_ve_surerken_degisiklik(kurulu):
    S, s, c = kurulu
    S.is_ = _is()
    assert c.post("/api/engel", json={"kip": "rastgele", "tohum": 70001}).status_code == 400
    assert c.post("/api/engel", json={"kip": "rastgele", "tohum": 5}).status_code == 200
    assert s.boru.L[-1]["k"] == "rota" and s.boru.L[-1]["tohum"] == 5
    s.surde = True
    assert "sürüyor" in c.post("/api/engel", json={"kip": "yok"}).get_json()["hata"]
    assert "sürüyor" in c.post("/api/surus", json={}).get_json()["hata"]


def test_tarama_bitmeden_surus_baslamaz(kurulu):
    S, _, c = kurulu
    S.is_ = _is(bitti=False)
    assert "taranıyor" in c.post("/api/surus", json={}).get_json()["hata"]


def test_engel_yeri_rota_istegine_yazilmaz(kurulu):
    """Surucu surecinden gelen engeller yalniz sayfaya gider; rota istegi nesnesi degismez."""
    S, s, c = kurulu
    S.is_ = _is()
    once = {k: id(v) for k, v in S.is_.sonuc.items()}
    s._ekle({"t": "engel", "engeller": [{"yer": ICERDE}], "tohum": 1})
    o = c.get("/api/surus/olay?son=0").get_json()["olay"]
    assert o[0]["engeller"][0]["yer"] == ICERDE
    assert {k: id(v) for k, v in S.is_.sonuc.items()} == once and not any("engel" in k for k in S.is_.__dict__)


def test_sunucu_yalniz_yerel_adrese_baglanir():
    import inspect
    assert 'make_server("127.0.0.1"' in inspect.getsource(SU.main)
