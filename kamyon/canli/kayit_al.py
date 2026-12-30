"""Bir gercek denemenin ekran kaydi: tiklama, tarama, rota, surus, karne. Sayfanin kendisi kaydedilir; ustune yalniz imlec cizilir.

  ortam_web/bin/python canli/kayit_al.py A_enlem,boylam B_enlem,boylam [tohum] [--arac=kucuk]     (sistem acikken)
     -> videolar/canli_deneme2.mp4   kesilmemis ham kayit
     -> videolar/canli_sunum.mp4     beklemeler (rota cizildikten yola cikana kadar, yolda cevre yukleme, plan) kesik; kesilen yerde 2 sn "bekleme kesildi" yazar. Surusun kendisi kesilmez.
  ortam_web/bin/python canli/kayit_al.py --kes      yalniz ikinci dosyayi, son kaydin karelerinden yeniden uretir
  --ekran: yalniz Asama 1'in uc ekran goruntusu -> videolar/canli_asama1_{1,2,3}.png
"""
import asyncio
import base64
import json
import os
import shutil
import subprocess
import sys

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ["PLAYWRIGHT_BROWSERS_PATH"] = os.path.join(KOK, "ortam_web", "chromium")
YER, VID = os.path.join(KOK, "logs", "canli7", "video"), os.path.join(KOK, "videolar")
from playwright.async_api import async_playwright   # noqa: E402

IMLEC = """(() => { const i = document.createElement('div');
 i.innerHTML = '<svg width="26" height="34" viewBox="0 0 17 22"><path d="M1 1 L1 17 L5 13.4 L7.8 20 L10.6 18.8 L7.8 12.4 L13.4 12.2 Z" fill="#111" stroke="#fff" stroke-width="1.4"/></svg>';
 i.style.cssText = 'position:fixed;left:900px;top:450px;z-index:99999;pointer-events:none'; document.body.append(i);
 addEventListener('mousemove', e => { i.style.left = e.clientX + 'px'; i.style.top = e.clientY + 'px'; }, true); })();"""
NOKTA = "([a,b]) => { const p = H.latLngToContainerPoint([a,b]), r = document.querySelector('#harita').getBoundingClientRect(); return [r.x + p.x, r.y + p.y]; }"


# sayfanin kendi durumu: tir beklemede mi, neden
DURUM_JS = "(() => !D.suruyor ? '' : D.yukleme ? 'yukleme' : !D.yer ? 'konuyor' : document.querySelector('#kisa').textContent === 'Tır yolunu planlıyor' ? 'plan' : (document.querySelector('#kare').hidden || !document.querySelector('#goruntuYazi').hidden) ? 'goruntu' : 'surus')()"


def uret(kare, durum):
    """kare: her JPEG'in ani. durum: [(an, durum)]. Iki dosyayi uretir."""
    son = kare[-1] + 0.5
    # beklemeler: 'surus' ve '' disindaki araliklar; aralarindaki 0,6 sn'den kisa bosluklar da birlesir
    B = []
    for (t, q), (t2, _) in zip(durum, durum[1:] + [(son, "")]):
        if q not in ("", "surus"):
            if B and t - B[-1][1] < 0.6:
                B[-1][1] = t2
            else:
                B.append([t, t2])
    B = [(a - 0.15, b + 0.25) for a, b in B if b - a > 0.15]      # ekrandaki degisim ornekten biraz once/sonra gorunur

    def yaz(ad, parca, ek=""):
        """parca: [(bas, son)] gosterilecek araliklar"""
        L = []
        for a, b in parca:
            for i, t in enumerate(kare):
                u, v = max(a, t), min(b, kare[i + 1] if i + 1 < len(kare) else son)
                if v - u > 1e-3:
                    L.append("file '%06d.jpg'\nduration %.4f\n" % (i, v - u))
        l = os.path.join(YER, ad + ".txt")
        open(l, "w").write("".join(L))
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", l, "-vf", "fps=30" + ek, "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                        os.path.join(VID, ad + ".mp4")], check=True)
        print("videolar/%s.mp4  %.0f sn" % (ad, sum(b - a for a, b in parca)))
    yaz("canli_deneme2", [(kare[0], son)])
    P, a = [], kare[0]
    for u, v in B:
        P.append((a, u))
        a = v
    P.append((a, son))
    P = [q for q in P if q[1] - q[0] > 0.05]
    ek, t = "", 0.0
    for q in P[:-1]:
        t += q[1] - q[0]
        ek += ",drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf:text='bekleme kesildi':fontsize=34:fontcolor=white:box=1:boxcolor=black@0.75:boxborderw=14:x=w-tw-36:y=h-th-60:enable='between(t,%.2f,%.2f)'" % (t, t + 2.0)
    yaz("canli_sunum", P, ek)
    json.dump({"kesilen": [[round(u - kare[0], 2), round(v - kare[0], 2)] for u, v in B]}, open(os.path.join(YER, "kesim.json"), "w"))
    print("kesilen: %d yer, %.0f sn" % (len(B), sum(v - u for u, v in B)))


async def main():
    if "--kes" in sys.argv:
        uret(*json.load(open(os.path.join(YER, "an.json"))))
        return
    ek = [q for q in sys.argv[1:] if not q.startswith("--")]
    A, B = ([float(v) for v in q.split(",")] for q in ek[:2])
    tohum, ekran = int(ek[2]) if len(ek) > 2 else 1, "--ekran" in sys.argv
    shutil.rmtree(YER, ignore_errors=True)
    os.makedirs(YER)
    kare, durum = [], []
    ar = next((q[7:] for q in sys.argv if q.startswith("--arac=")), "tir")
    async with async_playwright() as p:
        t = await p.chromium.launch(args=["--force-color-profile=srgb"])
        s = await (await t.new_context(viewport={"width": 1920, "height": 1080}, locale="tr-TR")).new_page()
        await s.goto("http://127.0.0.1:8780/")
        await s.wait_for_function("document.querySelector('#kisa').textContent.includes('A noktasına')", timeout=120000)
        yer = [900.0, 450.0]

        async def tikla(x, y, sn=0.9):
            x0, y0 = yer
            for i in range(1, 25):
                u = i / 24
                u = u * u * (3 - 2 * u)
                await s.mouse.move(x0 + (x - x0) * u, y0 + (y - y0) * u)
                await asyncio.sleep(sn / 24)
            yer[:] = [x, y]
            await s.mouse.click(x, y)

        async def dugme(q):
            k = await s.locator(q).bounding_box()
            await tikla(k["x"] + k["width"] / 2, k["y"] + k["height"] / 2)
        if ekran:
            await tikla(*await s.evaluate(NOKTA, A))
            await s.wait_for_function("document.querySelector('#kisa').textContent.includes('B noktasına')")
            await tikla(*await s.evaluate(NOKTA, B))
            await s.wait_for_function("+document.querySelector('#nKare').textContent > 14", polling=30)
            await s.screenshot(path=os.path.join(VID, "canli_asama1_1.png"))
            await s.wait_for_function("document.querySelector('#kisa').textContent.includes('Rota hazır')", timeout=60000)
            await asyncio.sleep(8)
            await s.screenshot(path=os.path.join(VID, "canli_asama1_2.png"))
            m = await s.evaluate("(() => { const b = []; kat.bina.eachLayer(l => { if (l.options.color === '#d11f1f') b.push(l.getBounds().getCenter()); }); const r = D.rota.rota; let en = [1e9]; for (const q of b) for (const p of r) { const d = H.distance(q, p); if (d < en[0]) en = [d, q]; } H.setView(en[1], 18.5, {animate:false}); return en[0]; })()")
            await asyncio.sleep(2)
            await s.screenshot(path=os.path.join(VID, "canli_asama1_3.png"))
            print("3 ekran goruntusu; rotaya en yakin yikik isareti %.0f m" % m)
            await t.close()
            return
        await s.wait_for_function("D.carla === true", timeout=240000)
        await s.evaluate(IMLEC)
        if ar != "tir":
            await s.evaluate("document.querySelector('#arac button[data-a=%s]').click()" % ar)
            await asyncio.sleep(2)
        cdp = await s.context.new_cdp_session(s)

        def al(e):
            i = len(kare)
            kare.append(e["metadata"]["timestamp"])
            open(os.path.join(YER, "%06d.jpg" % i), "wb").write(base64.b64decode(e["data"]))
            asyncio.ensure_future(cdp.send("Page.screencastFrameAck", {"sessionId": e["sessionId"]}))
        cdp.on("Page.screencastFrame", al)
        await cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 88, "everyNthFrame": 2})
        await asyncio.sleep(2)
        await s.evaluate("([a,b]) => H.fitBounds(L.latLngBounds([a,b]).pad(.6))", [A, B])      # once yakinlas: uzaktan tiklama yan sokaga oturabilir
        await asyncio.sleep(2)
        await tikla(*await s.evaluate(NOKTA, A))
        await s.wait_for_function("document.querySelector('#kisa').textContent.includes('B noktasına')")
        await asyncio.sleep(1.0)
        await tikla(*await s.evaluate(NOKTA, B))
        await s.wait_for_function("document.querySelector('#kisa').textContent.includes('Rota hazır')", timeout=60000)
        import time
        durum.append((time.time() + 2.5, "hazirlik"))        # sunumda rota gorulduktan hemen sonra yola cikilir
        await s.evaluate("engelIste({kip:'rastgele', tohum:%d})" % tohum)
        await s.wait_for_function("!document.querySelector('#basla').disabled", timeout=60000)
        await asyncio.sleep(3)
        await dugme("#basla")

        async def izle():                                    # beklemelerin yeri: sayfanin durumu saniyede 20 kez
            while True:
                q = await s.evaluate(DURUM_JS)
                if not durum or durum[-1][1] != q:
                    durum.append((time.time(), q))
                await asyncio.sleep(0.05)
        iz = asyncio.ensure_future(izle())
        await s.wait_for_function("D.yer !== null && D.suruyor", timeout=300000)
        for i in range(1500):                                # surus: kamera arada degisir
            await asyncio.sleep(1)
            if i and i % 40 == 0:
                await dugme("#kamera button[data-k=%s]" % ("arka", "kus", "arka", "on")[(i // 40) % 4])
            if await s.evaluate("!document.querySelector('#karne').hidden"):
                break
        await s.evaluate("document.querySelector('#yan').scrollTo({top:9999, behavior:'smooth'}); document.querySelector('#karne').scrollIntoView({behavior:'smooth', block:'center'})")
        await asyncio.sleep(5)
        iz.cancel()
        await cdp.send("Page.stopScreencast")
        await asyncio.sleep(0.5)
        print(await s.evaluate("document.querySelector('#durum').innerText + ' | ' + document.querySelector('#karne').innerText"))
        await t.close()
    json.dump([kare, durum], open(os.path.join(YER, "an.json"), "w"))
    uret(kare, durum)


asyncio.run(main())
