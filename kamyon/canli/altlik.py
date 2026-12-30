"""Uydu altligi: birlesik GeoTIFF -> harita karolari (web Mercator, 256 px). Goruntu, olculen kayma kadar geri alinir; boylece yollar ve bina isaretleri fotografin ustune oturur."""
import functools
import math

import cv2
import numpy as np

from canli import alan as A

R = 20037508.342789244


class Altlik:
    def __init__(self, yol, kayma):
        import rasterio
        with rasterio.open(yol) as s:
            x, self.tr = np.moveaxis(s.read([1, 2, 3]), 0, -1), s.transform
        self.kat = [np.ascontiguousarray(x)]                # piramit: 1, 1/2, 1/4 ...
        while max(self.kat[-1].shape[:2]) > 600:
            h, w = self.kat[-1].shape[:2]
            self.kat.append(cv2.resize(self.kat[-1], (w // 2, h // 2), interpolation=cv2.INTER_AREA))
        self.dy, self.dx = kayma

    @functools.lru_cache(maxsize=4000)
    def karo(self, z, x, y, boy=256):
        """-> JPEG baytlari ya da None (alan disi)"""
        n = 2 ** z
        g = np.linspace(0, 1, 9)
        mx = -R + 2 * R * (x + g) / n
        my = R - 2 * R * (y + g) / n
        X, Y = np.meshgrid(mx, my)
        ux, uy = A.cevir("EPSG:3857", A.UTM).transform(X.ravel(), Y.ravel())
        ux, uy = np.asarray(ux).reshape(9, 9) + self.dx, np.asarray(uy).reshape(9, 9) - self.dy
        c, r = (ux - self.tr.c) / self.tr.a, (uy - self.tr.f) / self.tr.e
        H, W = self.kat[0].shape[:2]
        if c.max() < 0 or r.max() < 0 or c.min() > W or r.min() > H:
            return None
        k = int(np.clip(math.floor(math.log2(max((c.max() - c.min()) / boy, 1e-6))), 0, len(self.kat) - 1))
        im = self.kat[k]
        q = (np.arange(boy) + 0.5) / boy * 8
        qx, qy = np.meshgrid(q.astype(np.float32), q.astype(np.float32))
        mc = cv2.remap(c.astype(np.float32), qx, qy, cv2.INTER_LINEAR) / 2 ** k - 0.5
        mr = cv2.remap(r.astype(np.float32), qx, qy, cv2.INTER_LINEAR) / 2 ** k - 0.5
        o = cv2.remap(im, mc, mr, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(233, 236, 239))
        return cv2.imencode(".jpg", o[:, :, ::-1], [cv2.IMWRITE_JPEG_QUALITY, 88])[1].tobytes()
