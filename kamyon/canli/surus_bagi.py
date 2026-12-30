"""Sunucu ile surucu sureci arasindaki kopru. Sunucu yalniz iletir: engel ve karne bilgisi sayfaya gider, rota koduna GITMEZ."""
import multiprocessing as mp
import threading
import time

from flask import Response, jsonify, request


class Surucu:
    def __init__(self):
        ctx = mp.get_context("spawn")
        self.boru, cocuk = ctx.Pipe()
        from canli.surus import ana
        self.p = ctx.Process(target=ana, args=(cocuk,))
        self.p.start()
        cocuk.close()
        self.kilit = threading.Lock()
        self.olay, self.no = [], 0                          # sayfaya giden olaylar (kare haric)
        self.kare, self.kare_no, self.kare_t, self.yeni = None, 0, 0.0, threading.Condition()
        self.asama, self.hazir, self.surde, self.kip, self.tohum = "3B şehir hazırlanıyor", False, False, "rastgele", 1
        self.son_rota = None
        threading.Thread(target=self._oku, daemon=True).start()

    def _oku(self):
        while True:
            try:
                d = self.boru.recv()
            except (EOFError, OSError):
                self.asama, self.hazir, self.surde, self.oldu = "Sürücü süreci kapandı", False, False, True
                self._ekle({"t": "uyari", "metin": "Sürücü süreci kapandı; sistemi yeniden başlat."})
                return
            if d["t"] == "kare":
                with self.yeni:
                    self.kare, self.kare_no, self.kare_t = d["jpg"], self.kare_no + 1, time.time()
                    self.yeni.notify_all()
                continue
            if d["t"] == "carla":
                self.carla_pid = d["pid"]
                continue
            if d["t"] == "asama":
                self.asama = d["metin"]
                self.hazir = self.hazir or d["metin"] == "3B şehir hazır"
            elif d["t"] == "yukleme":
                self.asama = "%s: %%%d" % (d["metin"], d["yuzde"])
            elif d["t"] == "karne":
                self.surde = False
            elif d["t"] == "engel":
                self.tohum = d["tohum"]
            self._ekle(d)

    def _ekle(self, d):
        self.no += 1
        self.olay.append({"no": self.no, **d})
        if len(self.olay) > 4000:
            del self.olay[:2000]

    def yolla(self, **k):
        with self.kilit:
            self.boru.send(k)

    def suruyor(self):
        return self.surde

    carla_pid = None                                        # surucu surecinin actigi CARLA
    oldu = False                                            # surucu sureci kapandi mi

    def goruntu_nedeni(self):
        """Yeni kare yokken sayfada yazacak GERCEK neden."""
        if self.oldu:
            return "Sürücü süreci kapandı; sistemi yeniden başlat."
        if not self.surde:
            return "Sürüş yok; görüntü sürüş başlayınca gelir."
        if self.asama != "Sürüyor":
            return self.asama
        if self.kare is None:
            return "Kamera açılıyor; ilk kare bekleniyor."
        return "3B benzetimden %.0f saniyedir yeni kare gelmiyor; kamera yeniden açılıyor." % (time.time() - self.kare_t)

    def kapat(self):
        try:
            self.yolla(k="kapat")
        except (BrokenPipeError, OSError):
            pass
        self.p.join(25)
        if self.p.is_alive():
            self.p.terminate()
            self.p.join(5)
        self._carla_kalmasin()

    def _carla_kalmasin(self):
        """Surucu sureci acilisin ortasinda sonlanirsa actigi CARLA geride kaliyor, sonraki acilis ona takiliyordu. Yalniz BIZIM actigimiz surec kapatilir."""
        import os
        import signal
        try:
            if self.carla_pid and b"CarlaUE4" in open("/proc/%d/cmdline" % self.carla_pid, "rb").read():
                os.kill(self.carla_pid, signal.SIGKILL)
        except OSError:
            pass

    # ---- sunucuya eklenen adresler ----
    def baglan(self, app, S, nokta):
        def rota_hazir():
            q = S.is_
            if q is None or not q.hazir.is_set() or not q.sonuc:
                raise ValueError("Önce A ve B seçip rotayı çizdir.")
            return q

        def bos():
            if self.surde:
                raise ValueError("Sürüş sürüyor; önce Durdur'a bas.")

        @app.post("/api/engel")
        def engel():
            bos()
            d, q = request.get_json(), rota_hazir()
            kip = d.get("kip", self.kip)
            if kip not in ("rastgele", "elle", "yok"):
                raise ValueError("Bilinmeyen engel seçimi")
            if d.get("is") == "ekle":
                self.yolla(k="engel_ekle", nokta=nokta(d.get("nokta")), tur=str(d.get("tur")))
            elif d.get("is") == "sil":
                self.yolla(k="engel_sil", no=int(d.get("no", -1)))
            else:
                self.kip = kip
                th = int(d.get("tohum") or self.tohum)
                if not 0 < th < 10 ** 6 or 70000 <= th <= 79999:
                    raise ValueError("Bu tohum kullanılamaz")
                if self.son_rota is not q.sonuc["xy"]:      # rota yenilendiyse engeller de yeni rotaya konur
                    self.son_rota = q.sonuc["xy"]
                    self.yolla(k="rota", xy=q.sonuc["xy"].tolist(), arac=q.arac, kip=kip, tohum=th)
                else:
                    self.yolla(k="engel_kip", kip=kip, tohum=th)
            return jsonify(tamam=True)

        @app.post("/api/surus")
        def surus():
            bos()
            q = rota_hazir()
            if not self.hazir:
                raise ValueError("3B şehir henüz hazır değil: " + self.asama)
            if not q.tamam.is_set():
                raise ValueError("Alanın kalanı taranıyor; birkaç saniye sonra yeniden dene.")
            ag, r, H = S.ag, q.sonuc, q.hasar
            _, _, yasak, imk, _ = ag.girilir(q.arac)
            kk = [list(e[:3]) for i, y in enumerate(ag.yollar) if H.kapali[i] for e in y["kenarlar"]]
            self.surde = True
            with self.yeni:
                self.kare = None
            self.yolla(k="basla", d={"A": r["A"], "B": r["B"], "arac": q.arac, "kapali": r["kapali"], "ceza": r["ceza"], "yasak": sorted(yasak), "imkansiz": sorted(imk), "kapali_kenar": kk, "parcalar": [int(p) for p in r["parcalar"]]})
            return jsonify(tamam=True)

        @app.post("/api/surus/dur")
        def surus_dur():
            self.yolla(k="dur")
            return jsonify(tamam=True)

        @app.post("/api/kamera")
        def kamera():
            self.yolla(k="kamera", ad=str(request.get_json().get("ad")))
            return jsonify(tamam=True)

        @app.get("/api/surus/olay")
        def surus_olay():
            son = request.args.get("son", type=int)
            L = [] if son is None else [o for o in self.olay if o["no"] > son][:200]
            return jsonify(olay=L, son=L[-1]["no"] if L else (self.no if son is None else son), hazir=self.hazir, asama=self.asama, surde=self.surde, kare=self.kare_no)

        @app.get("/api/kare")
        def kare():
            """Son kare (son= verilen numaradan yeniyse). En cok 2 sn bekler; yoksa neden gelmedigini soyler. Tek tek istenir: MJPEG akisinda kare ayraci
            JPEG'in icinde rastgele cikinca tarayici resmi kalici birakiyor ve bunu bildirmiyordu (RAPOR7.md, 1)."""
            son = request.args.get("son", -1, type=int)
            with self.yeni:
                self.yeni.wait_for(lambda: self.kare is not None and self.kare_no != son, timeout=2)
                k, m = self.kare, self.kare_no
            if k is None or m == son:
                return jsonify(kare=None, neden=self.goruntu_nedeni())
            return Response(k, mimetype="image/jpeg", headers={"Cache-Control": "no-store", "X-Kare": str(m)})
