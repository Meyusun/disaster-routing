"""Canli deprem rota sayfasinin sunucusu. YALNIZ 127.0.0.1.

  canli/py -m canli.sunucu [--port 8780] [--surussuz]
Rota tarafi (tarama, model, S7, A*) bu surectedir. 3B dunya ve surucu AYRI surectedir (canli/surus.py): enkazin ve insanlarin gercek yeri burada tutulmaz.
"""
import argparse
import json
import os
import threading
import time

import pyproj  # noqa: F401
import numpy as np
from flask import Flask, Response, abort, jsonify, request, send_from_directory

from canli import alan as A

BURA = os.path.dirname(os.path.abspath(__file__))
LEAFLET = os.path.join(A.AFET, "web", "static", "leaflet")


class Sistem:
    """Acilista bir kez kurulan parcalar + son istek."""

    def __init__(self):
        self.asama, self.hazir, self.hata = "Başlıyor", threading.Event(), None
        self.is_, self.no, self.kilit = None, 0, threading.Lock()

    def kur(self):
        try:
            from canli import erisim, model as M, rota as Ro
            from canli.altlik import Altlik
            kay = json.load(open(A.KAYMA))[A.SONRA[1]][:2]
            self.asama = "Uydu fotoğrafı açılıyor"
            self.altlik = Altlik(A.goruntu(A.SONRA), kay)
            self.asama = "Bina yerleri ve yollar yükleniyor"
            self.img = M.Goruntu(A.goruntu(A.SONRA), kay)
            self.ag = Ro.Ag(self.img)
            for q in erisim.ARAC:
                self.ag.girilir(q)
            self.asama = "Hasar modeli yükleniyor"
            self.f = M.yukle()
            self.asama = "Hazır"
            self.hazir.set()
        except Exception as e:
            import traceback
            traceback.print_exc()
            self.hata = self.asama = "Açılamadı: %s: %s" % (type(e).__name__, e)

    def basla(self, arac, a, b, ayni):
        from canli import rota as Ro
        with self.kilit:
            es = self.is_
            if es and es.is_alive():
                es.dur.set()
                es.join(20)
            self.no += 1
            t = es.tarama if ayni and es and es.tarama.yapilan else None
            self.is_ = Ro.Istek(self.ag, self.f, arac, a, b, tarama=t)
            self.is_.kimlik = self.no
            self.is_.start()
            return self.is_


def uygulama(S, surucu=None, port=8780):
    app = Flask(__name__, static_folder=None)
    app.json.ensure_ascii = False

    @app.before_request
    def yalniz_yerel():
        """Baska bir sitenin bu sunucuya istek yollamasini engeller."""
        if request.host.split(":")[0] not in ("127.0.0.1", "localhost"):
            abort(403)
        if request.method == "POST" and not request.is_json:
            abort(415)

    @app.errorhandler(ValueError)
    def _hata(e):
        return jsonify(hata=str(e)), 400

    def gerek():
        if not S.hazir.is_set():
            raise ValueError("Sistem henüz hazır değil: " + S.asama)

    def nokta(q):
        try:
            la, lo = float(q[0]), float(q[1])
        except (TypeError, ValueError, IndexError):
            raise ValueError("Nokta [enlem, boylam] olmalı")
        w, s, e, n = A.kutu_derece()
        if not (s <= la <= n and w <= lo <= e):
            raise ValueError("Nokta uydu fotoğrafının dışında")
        return la, lo

    def arac(q):
        from canli.erisim import ARAC
        if q not in ARAC:
            raise ValueError("Bilinmeyen araç")
        return q

    @app.get("/")
    def ana():
        return send_from_directory(BURA, "sayfa.html")

    @app.get("/leaflet/<path:p>")
    def leaflet(p):
        return send_from_directory(LEAFLET, p)

    @app.get("/uydu/<int:z>/<int:x>/<int:y>.jpg")
    def uydu(z, x, y):
        if not hasattr(S, "altlik") or not 10 <= z <= 21:
            abort(404)
        k = S.altlik.karo(z, x, y)
        return Response(k, mimetype="image/jpeg", headers={"Cache-Control": "max-age=3600"}) if k else ("", 204)

    @app.get("/api/bilgi")
    def bilgi():
        w, s, e, n = A.kutu_derece()
        d = {"hazir": S.hazir.is_set(), "asama": S.asama, "hata": S.hata, "kutu": [[s, w], [n, e]], "cekim": A.SONRA, "osm": A.TARIH, "surus": bool(surucu)}
        if S.hazir.is_set():
            from canli import erisim, model as M, rota as Ro
            G, K = S.img, []
            # ekranda gosterilen hucre: bindirmenin ortasindan kesilir
            sinir = lambda L, i, son: (0 if i == 0 else (L[i] + L[i - 1] + M.KARO) / 2, son if i == len(L) - 1 else (L[i + 1] + L[i] + M.KARO) / 2)
            for i, j in G.kareler:
                (r0, r1), (c0, c1) = sinir(G.R, i, G.H), sinir(G.C, j, G.W)
                K.append(["%d-%d" % (i, j), Ro.derece([G.tr * q for q in ((c0, r0), (c1, r0), (c1, r1), (c0, r1))], A.UTM)])
            d.update(kareler=K, T=M.esik(), araclar={k: {"ad": v[0], "yuzde": erisim.oku(k)[3]["ulasilan_yuzde_manevrayla"]} for k, v in erisim.ARAC.items()})
        return jsonify(d)

    @app.get("/api/yollar")
    def yollar():
        """Aracin girebildigi / giremedigi yollar (hasardan bagimsiz)."""
        gerek()
        from canli import rota as Ro
        ok, *_ = S.ag.girilir(arac(request.args.get("arac", "tir")))
        n = np.bincount(np.maximum(S.ag.es, 0), weights=(ok & (S.ag.es >= 0)), minlength=len(S.ag.yollar))
        a, b = [], []
        for i, q in enumerate(S.ag.yol_xy):
            if max(abs(q).max(0)) > A.BOY / 2 + 25:         # fotografin disinda
                continue
            (a if n[i] > 0 else b).append(Ro.derece(q[np.unique(np.r_[0:len(q):4, len(q) - 1])]))
        return jsonify(girer=a, girmez=b)

    @app.post("/api/yer")
    def yer():
        gerek()
        from canli import rota as Ro
        d = request.get_json()
        L, m = S.ag.yerlestir(arac(d.get("arac")), *nokta(d.get("nokta")), bool(d.get("bas")))
        return jsonify(yer=Ro.derece([L[0][:2]])[0], kayma_m=round(m, 1))

    @app.post("/api/rota")
    def rota():
        gerek()
        d = request.get_json()
        if surucu and surucu.suruyor():
            raise ValueError("Sürüş sürüyor; önce Durdur'a basın.")
        q = S.basla(arac(d.get("arac")), nokta(d.get("a")), nokta(d.get("b")), bool(d.get("ayni")))
        return jsonify(kimlik=q.kimlik)

    @app.get("/api/olay")
    def olay():
        q, k, son = S.is_, request.args.get("is", type=int), request.args.get("son", 0, type=int)
        if q is None or q.kimlik != k:
            return jsonify(olay=[], bitti=True, eski=True)
        b = q.tamam.is_set()
        return jsonify(olay=q.olay[son:son + 40], bitti=b and son + 40 >= len(q.olay), sn=round(time.time() - q.t0, 1))

    @app.post("/api/dur")
    def dur():
        if S.is_:
            S.is_.dur.set()
        return jsonify(tamam=True)

    if surucu:
        surucu.baglan(app, S, nokta)
    return app


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8780)
    ap.add_argument("--surussuz", action="store_true", help="yalniz tarama ve rota (CARLA gerekmez)")
    a = ap.parse_args()
    S, surucu = Sistem(), None
    if not a.surussuz:
        from canli.surus_bagi import Surucu
        surucu = Surucu()
    threading.Thread(target=S.kur, daemon=True).start()
    from werkzeug.serving import make_server
    import logging
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    s = make_server("127.0.0.1", a.port, uygulama(S, surucu, a.port), threaded=True)
    import signal

    def bitir(*_):
        raise KeyboardInterrupt
    for q in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):    # pencere kapansa da CARLA acik kalmasin
        signal.signal(q, bitir)
    print("Sayfa: http://127.0.0.1:%d" % a.port, flush=True)
    try:
        s.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if surucu:
            surucu.kapat()


if __name__ == "__main__":
    main()
