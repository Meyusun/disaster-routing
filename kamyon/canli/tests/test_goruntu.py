"""3B goruntu akisi: kesilirse kendiliginden geri gelir, gelmiyorsa kutuda gercek neden yazar (RAPOR7.md, 1).

Eski hata: MJPEG akisinin 3 baytlik kare ayraci (--k) JPEG'in icinde de cikiyordu; Chromium kareyi oradan bolup resmi kalici birakiyor, sayfa bunu fark etmiyordu.
Tarayici testi gercek sayfayi ve gercek sunucu kodunu kullanir; yalniz surucu sureci sahtedir. Ayri ortamdaki (ortam_web) Chromium yoksa atlanir."""
import json
import os
import subprocess
import threading
import time

import numpy as np
import pytest

from canli import alan as A, sunucu as SU
from canli.surus_bagi import Surucu

PY = os.path.join(A.KOK, "ortam_web", "bin", "python")


class Boru:
    def __init__(self):
        self.L = []

    def send(self, d):
        self.L.append(d)


def _kopru():
    s = Surucu.__new__(Surucu)
    s.boru, s.kilit, s.olay, s.no, s.kare, s.kare_no, s.kare_t, s.yeni = Boru(), threading.Lock(), [], 0, None, 0, 0.0, threading.Condition()
    s.asama, s.hazir, s.surde, s.kip, s.tohum, s.son_rota = "Sürüyor", True, True, "rastgele", 1, None
    return s


def _jpeg(renk, icinde=b""):
    import cv2
    k = cv2.imencode(".jpg", np.full((90, 160, 3), renk, np.uint8))[1].tobytes()
    return k[:-2] + icinde + k[-2:]


def test_kare_ucu_yeni_kareyi_ya_da_nedeni_verir():
    s = _kopru()
    c = SU.uygulama(SU.Sistem(), s).test_client()
    s.kare, s.kare_no, s.kare_t = _jpeg((9, 9, 200), b"--k--k--"), 5, time.time()
    r = c.get("/api/kare?son=4")
    assert r.mimetype == "image/jpeg" and r.headers["X-Kare"] == "5" and r.data == s.kare      # ayrac yok: icindeki baytlar onemsiz
    assert "yeni kare gelmiyor" in c.get("/api/kare?son=5").get_json()["neden"]


@pytest.mark.parametrize("d,beklenen", [(dict(asama="Yeni yolun çevresi yükleniyor: %40"), "Yeni yolun çevresi yükleniyor: %40"), (dict(surde=False), "Sürüş yok"), (dict(oldu=True, surde=False), "süreci kapandı"), (dict(kare=None), "ilk kare"), (dict(asama="Tır A'ya konuyor"), "Tır A'ya konuyor")])
def test_neden_gercek_durumu_soyler(d, beklenen):
    s = _kopru()
    s.kare, s.kare_t = b"x", time.time() - 9
    s.__dict__.update(d)
    assert beklenen in s.goruntu_nedeni()


def test_mjpeg_akisi_kalmadi():
    assert "mjpg" not in open(os.path.join(os.path.dirname(SU.__file__), "sayfa.html"), encoding="utf-8").read()


def test_kamera_susarsa_yeniden_acilir(monkeypatch):
    from canli.surus import Kamera
    K = Kamera.__new__(Kamera)
    K.__init__(None, lambda d: None, {"ad": "arka"})
    ac = []
    monkeypatch.setattr(K, "_ac", lambda ad: (ac.append(ad), setattr(K, "ad", ad), setattr(K, "gorulen", time.time())))
    K.s, K.carla = type("S", (), {"set_transform": lambda *a: None})(), type("C", (), {k: staticmethod(lambda *a, **q: None) for k in ("Transform", "Location", "Rotation")})
    K.once(0, 0, 0)
    K.once(0, 0, 0)
    assert ac == ["arka"] and K.yeniden == 0
    K.gorulen -= K.KOR_SN + 0.1
    K.once(0, 0, 0)
    assert ac == ["arka", "arka"] and K.yeniden == 1


def test_en_uzun_kare_boslugu_olculur():
    from canli.surus import Kamera
    from types import SimpleNamespace as N
    K = Kamera(None, lambda d: None, {"ad": "arka"})
    kare = N(raw_data=np.zeros((4, 4, 4), np.uint8).tobytes(), height=4, width=4)
    for bekle in (0.0, 0.01, 0.25):
        time.sleep(bekle)
        K.q.put(kare)
        K.sonra(7.0, her=True)
    assert K.say == 3 and 0.24 < K.en_uzun < 0.6 and K.en_uzun_an == 7.0


def test_kare_hangi_adima_denk_gelirse_gelsin_gider():
    """Kareler yalniz tek (ya da yalniz cift) adimlarda gelse de goruntu akar; hizi iki adimda bir kareyi gecmez."""
    from canli.surus import Kamera
    from types import SimpleNamespace as N
    kare = N(raw_data=np.zeros((4, 4, 4), np.uint8).tobytes(), height=4, width=4)
    for gelir, n in ((lambda i: i % 2 == 1, 10), (lambda i: i % 2 == 0, 10), (lambda i: True, 10), (lambda i: i % 5 == 0, 4)):
        G = []
        K = Kamera(None, G.append, {"ad": "arka"})
        for i in range(20):
            if gelir(i):
                K.q.put(kare)
            K.sonra()
        assert abs(len(G) - n) <= 1


TARAYICI = r'''
import asyncio, json, os, sys
os.environ["PLAYWRIGHT_BROWSERS_PATH"] = sys.argv[2]
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        t = await p.chromium.launch(); s = await t.new_page(viewport={"width": 1600, "height": 900})
        await s.goto(sys.argv[1]); C = {}
        await s.wait_for_function("typeof kareDongu === 'function'")
        await s.evaluate("D.suruyor = true; D.yer = [0, 0]; document.querySelector('#surusKart').hidden = false; void kareDongu()")
        renk = "(() => { const k = document.querySelector('#kare'); if(k.hidden || !k.naturalWidth) return null; const c = document.createElement('canvas'); c.width = c.height = 1; const x = c.getContext('2d'); x.drawImage(k, 0, 0, 1, 1); return [...x.getImageData(0, 0, 1, 1).data].slice(0, 3); })()"
        yazi = "(() => { const y = document.querySelector('#goruntuYazi'); return y.hidden ? '' : y.textContent; })()"
        async def bekle(k, sn=9):
            for _ in range(int(sn * 10)):
                r = await s.evaluate(renk), await s.evaluate(yazi)
                if k(*r): return r
                await asyncio.sleep(.1)
            return ["OLMADI", *r]
        for ad in ("akar", "kopuk", "geri", "sessiz", "geri2", "bozuk", "geri3"):
            await s.context.request.get(sys.argv[1] + "asama/" + ad)
            k = {"akar": lambda r, y: r and not y, "geri": lambda r, y: r and not y, "geri2": lambda r, y: r and not y, "geri3": lambda r, y: r and not y,
                 "kopuk": lambda r, y: r and "kesildi" in y, "sessiz": lambda r, y: r and "yeni kare gelmiyor" in y, "bozuk": lambda r, y: r and "bozuk" in y}[ad]
            C[ad] = await bekle(k)
        print("SONUC " + json.dumps(C)); await t.close()
asyncio.run(main())
'''


@pytest.mark.skipif(not os.path.exists(PY), reason="ortam_web (Chromium) yok")
def test_sayfa_kesintiden_kendiliginden_doner():
    from flask import abort, request
    from werkzeug.serving import make_server
    s = _kopru()
    app, d = SU.uygulama(SU.Sistem(), s), {"ad": "akar"}

    @app.get("/asama/<ad>")
    def asama(ad):
        d["ad"] = ad
        return "ok"

    @app.before_request
    def kes():
        if d["ad"] == "kopuk" and request.path == "/api/kare":
            abort(503)
    dur = threading.Event()

    def ak():
        i = 0
        while not dur.is_set():
            time.sleep(0.05)
            if d["ad"] == "sessiz":
                continue
            i += 1
            k = _jpeg((0, 0, 255), b"--k--k\r\n\r\n")
            with s.yeni:
                s.kare, s.kare_no, s.kare_t = (k[:40] if d["ad"] == "bozuk" else k), i, time.time()
                s.yeni.notify_all()
    import logging
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    v = make_server("127.0.0.1", 0, app, threaded=True)
    for f in (v.serve_forever, ak):
        threading.Thread(target=f, daemon=True).start()
    try:
        r = subprocess.run([PY, "-c", TARAYICI, "http://127.0.0.1:%d/" % v.server_port, os.path.join(A.KOK, "ortam_web", "chromium")], capture_output=True, text=True, timeout=60)
    finally:
        dur.set()
        v.shutdown()
    L = [q for q in r.stdout.splitlines() if q.startswith("SONUC ")]
    assert L, r.stderr[-1500:]
    C = json.loads(L[0][6:])
    assert not [k for k, q in C.items() if q[0] == "OLMADI"], C
    assert C["akar"][0][0] > 200 and C["geri3"][0][0] > 200      # kirmizi kare gercekten ekranda


def test_acilista_kapaninca_carla_geride_kalmaz(tmp_path):
    """Acilisin ortasinda kapatilan sistem CARLA'yi birakiyordu. Yalniz kendi actigi surec, o da gercekten CARLA ise kapatilir."""
    b = tmp_path / "CarlaUE4-Linux-Shipping"
    b.symlink_to("/bin/sleep")
    bizim, baska = subprocess.Popen([str(b), "60"]), subprocess.Popen(["/bin/sleep", "60"])
    try:
        s = _kopru()
        s._carla_kalmasin()                                  # hic acilmamis
        s.carla_pid = baska.pid                              # numara baska surece gecmis
        s._carla_kalmasin()
        time.sleep(0.2)
        assert baska.poll() is None and bizim.poll() is None
        s.carla_pid = bizim.pid
        s._carla_kalmasin()
        assert bizim.wait(5) == -9
        s._carla_kalmasin()
    finally:
        for q in (bizim, baska):
            q.kill()
            q.wait()
