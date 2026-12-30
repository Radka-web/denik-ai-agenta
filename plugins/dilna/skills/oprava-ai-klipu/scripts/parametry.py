"""Parametry po snímcích: vyhlazený pohyb kamery (podobnost, kubický polynom v čase) a vzhled UI
(rozostření sigma, kontrast a, posun b) robustně z hlavičky příspěvku. Výstup: parametry.json."""
import sys
import json
import subprocess
import cv2
import numpy as np

SRC, POHYB, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
W_, H_ = 1280, 720


def cti_snimky(path):
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True, check=True)
    return np.frombuffer(p.stdout, np.uint8).reshape(-1, H_, W_, 3)


fr = cti_snimky(SRC)
n = len(fr)
res = json.load(open(POHYB))
t = np.arange(n) / 24.0

# podobnost M = [[s cos, -s sin, tx], [s sin, s cos, ty]] -> parametry, vážené počtem inlierů
s = np.array([r["s"] for r in res])
rot = np.radians([r["rot"] for r in res])
tx = np.array([r["tx"] for r in res])
ty = np.array([r["ty"] for r in res])
wts = np.sqrt(np.array([r["inl"] for r in res], float))
# odlehlá měření (chybné shody SIFT, např. snímek 87): roh karty o víc než 3 px od klouzavého mediánu -> váha 0
_rohy = np.array([[342, 10], [933, 10], [342, 715], [933, 715]], float)
_poz = np.array([[(np.array(r["M"])[:, :2] @ c + np.array(r["M"])[:, 2]) for c in _rohy] for r in res])  # n x 4 x 2
from numpy.lib.stride_tricks import sliding_window_view
_med = np.median(sliding_window_view(np.pad(_poz, ((3, 3), (0, 0), (0, 0)), mode="edge"), 7, axis=0), axis=-1)
_odch = np.abs(_poz - _med).max(axis=(1, 2))
odlehle = _odch > 3.0
print("vyřazená měření (snímky):", np.where(odlehle)[0].tolist())
wts = np.where(odlehle, 1e-6, wts)
# místní vyhlazení (klouzavý polynom 2. řádu přes 15 snímků): Omni kamera přibližuje a zase oddaluje
def sg15(v, k=15):
    half = k // 2
    out = np.empty_like(v)
    for j in range(len(v)):
        lo, hi = max(0, j - half), min(len(v), j + half + 1)
        c = np.polyfit(np.arange(lo, hi) - j, v[lo:hi], 2, w=wts[lo:hi])
        out[j] = c[-1]
    return out
fit = {}
for name, v in (("s", s), ("rot", rot), ("tx", tx), ("ty", ty)):
    fit[name] = sg15(v)
# rozdíl hladkého a měřeného pohybu v rozích karty (px)
rohy = np.array([[342, 10], [933, 10], [342, 715], [933, 715]], float)
dev = []
Ms = []
for i in range(n):
    def mat(sc, ro, x, y):
        return np.array([[sc * np.cos(ro), -sc * np.sin(ro), x], [sc * np.sin(ro), sc * np.cos(ro), y]])
    Mm = np.array(res[i]["M"])
    Mh = mat(fit["s"][i], fit["rot"][i], fit["tx"][i], fit["ty"][i])
    Ms.append(Mh)
    pm = (Mm[:, :2] @ rohy.T).T + Mm[:, 2]
    ph = (Mh[:, :2] @ rohy.T).T + Mh[:, 2]
    dev.append(np.abs(pm - ph).max())
dev = np.array(dev)
print(f"odchylka hladkého pohybu v rozích karty: medián {np.median(dev):.2f} px, p95 {np.percentile(dev,95):.2f}, max {dev.max():.2f} (snímek {dev.argmax()})")

# vzhled UI z hlavičky (jméno, datum, text) - oblast ve snímku 0
P0 = fr[0].astype(np.float32)
HX0, HY0, HX1, HY1 = 362, 26, 900, 130
sig_grid = np.arange(0.0, 2.51, 0.05)
out = []
for i in range(n):
    M = Ms[i]
    p = (M[:, :2] @ np.array([[HX0, HY0], [HX1, HY1]], float).T).T + M[:, 2]
    X0, Y0, X1, Y1 = int(p[0, 0]) + 2, int(p[0, 1]) + 2, int(p[1, 0]) - 2, int(p[1, 1]) - 2
    X0, Y0, X1, Y1 = max(X0, 10), max(Y0, 10), min(X1, W_ - 10), min(Y1, H_ - 10)   # jen viditelná část
    if Y1 - Y0 < 20 or X1 - X0 < 60:
        out.append(out[-1]); continue
    W0 = cv2.warpAffine(P0, M, (W_, H_), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REPLICATE)
    Wc = W0[Y0 - 8:Y1 + 8, X0 - 8:X1 + 8]
    C = fr[i][Y0:Y1, X0:X1].astype(np.float32).reshape(-1, 3)
    best = None
    for sg in sig_grid:
        B = (cv2.GaussianBlur(Wc, (0, 0), sg) if sg > 0 else Wc)[8:-8, 8:-8].reshape(-1, 3)
        b = B.mean(1)
        c = C.mean(1)
        wgt = np.ones_like(b)
        for _ in range(3):
            A = np.stack([b, np.ones_like(b)], 1) * wgt[:, None]
            a_, b_ = np.linalg.lstsq(A, c * wgt, rcond=None)[0]
            r = np.abs(a_ * b + b_ - c)
            wgt = (r < 20).astype(np.float32) + 0.05
        e = float(np.mean(np.minimum(r, 20)))
        if best is None or e < best[0]:
            best = (e, sg, a_, b_, float((r > 20).mean()))
    out.append(best)
    if i % 24 == 0 or i > 215:
        e, sg, a_, b_, odl = best
        print(f"{i:3d} t={i/24:5.2f} sigma={sg:.2f} a={a_:.3f} b={b_:+6.1f} chyba={e:.2f} odlehlé={odl*100:.1f}%")

sig = np.array([o[1] for o in out])
a = np.array([o[2] for o in out])
b = np.array([o[3] for o in out])
# vyhlazení v čase: klouzavý medián 7 + Savitzky-Golay jako klouzavý polynom 2. řádu na 13 snímků
def hladit(v, k=13):
    from numpy.lib.stride_tricks import sliding_window_view
    pad = np.pad(v, 3, mode="edge")
    med = np.median(sliding_window_view(pad, 7), axis=1)
    half = k // 2
    pad2 = np.pad(med, half, mode="edge")
    x = np.arange(-half, half + 1)
    V = np.vander(x, 3)
    coef = np.linalg.pinv(V)[-1]  # hodnota polynomu ve středu okna
    return np.array([coef @ pad2[j:j + k] for j in range(len(v))])
sig_h = np.maximum.accumulate(np.clip(hladit(sig), 0, None))  # rozostření jen přibývá
a_h = hladit(a)
b_h = hladit(b)
json.dump({"M": [m.tolist() for m in Ms], "sigma": sig_h.tolist(), "a": a_h.tolist(), "b": b_h.tolist(),
           "sigma_raw": sig.tolist(), "a_raw": a.tolist(), "b_raw": b.tolist()}, open(OUT, "w"))
for i in range(0, n, 24):
    print(f"hladké t={i/24:4.1f} sigma={sig_h[i]:.2f} a={a_h[i]:.3f} b={b_h[i]:+.1f}")
print(f"hladké t=9.96 sigma={sig_h[-1]:.2f} a={a_h[-1]:.3f} b={b_h[-1]:+.1f}")
