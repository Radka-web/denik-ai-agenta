"""Analýza klipu: barvy pozadí, pohyb kamery (podobnostní transformace vůči snímku 0), stabilita UI."""
import sys
import json
import cv2
import numpy as np

src = sys.argv[1]
out_json = sys.argv[2]

cap = cv2.VideoCapture(src)
frames = []
while True:
    ok, f = cap.read()
    if not ok:
        break
    frames.append(f)
cap.release()
n = len(frames)
h, w = frames[0].shape[:2]
print("snímků", n, "rozměr", w, h)

f0 = frames[0]
# barvy pozadí ve snímku 0 (BGR)
for name, (x, y) in {"vlevo": (100, 360), "vlevo_nahore": (20, 20), "vlevo_dole": (20, 700),
                     "vpravo": (1100, 360), "vpravo_nahore": (1200, 20), "karta_bila": (640, 128),
                     "karta_dole": (640, 712)}.items():
    patch = f0[y - 5:y + 6, x - 5:x + 6].reshape(-1, 3)
    print(f"{name:14s} BGR median {np.median(patch, axis=0)} std {patch.std(axis=0).round(2)}")

# profil šedi přes řádek y=360 vlevo od karty a vpravo
row = f0[360, :, :].astype(int).mean(axis=1)
print("řádek y=360, x po 40:", [int(row[x]) for x in range(0, w, 40)])
col = f0[:, 100, :].astype(int).mean(axis=1)
print("sloupec x=100, y po 40:", [int(col[y]) for y in range(0, h, 40)])

# maska UI ve snímku 0: vše mimo fotku (s rezervou)
IMG0 = (340, 133, 930, 481)  # x0,y0,x1,y1 přibližně, s rezervou
def ui_mask(shape, rect):
    m = np.full(shape[:2], 255, np.uint8)
    x0, y0, x1, y1 = rect
    m[max(0, y0):min(shape[0], y1), max(0, x0):min(shape[1], x1)] = 0
    return m

sift = cv2.SIFT_create(nfeatures=4000)
g0 = cv2.cvtColor(f0, cv2.COLOR_BGR2GRAY)
k0, d0 = sift.detectAndCompute(g0, ui_mask(g0.shape, IMG0))
print("SIFT body snímek 0:", len(k0))
bf = cv2.BFMatcher(cv2.NORM_L2)

res = []
prev = np.array([[1, 0, 0], [0, 1, 0]], np.float64)
for i in range(n):
    gi = cv2.cvtColor(frames[i], cv2.COLOR_BGR2GRAY)
    # obdélník fotky v čase i podle předchozího odhadu
    pts = np.array([[IMG0[0], IMG0[1]], [IMG0[2], IMG0[3]]], np.float64)
    tp = (prev[:, :2] @ pts.T).T + prev[:, 2]
    rect_i = (int(tp[0, 0]) - 8, int(tp[0, 1]) - 8, int(tp[1, 0]) + 8, int(tp[1, 1]) + 8)
    ki, di = sift.detectAndCompute(gi, ui_mask(gi.shape, rect_i))
    matches = bf.knnMatch(d0, di, k=2)
    good = [m for m, nn in (mm for mm in matches if len(mm) == 2) if m.distance < 0.75 * nn.distance]
    p0 = np.float32([k0[m.queryIdx].pt for m in good])
    pi = np.float32([ki[m.trainIdx].pt for m in good])
    M, inl = cv2.estimateAffinePartial2D(p0, pi, method=cv2.RANSAC, ransacReprojThreshold=1.0, maxIters=5000, confidence=0.999)
    inl = inl.ravel().astype(bool)
    proj = (M[:, :2] @ p0[inl].T).T + M[:, 2]
    err = np.linalg.norm(proj - pi[inl], axis=1)
    s = float(np.sqrt(M[0, 0] ** 2 + M[1, 0] ** 2))
    rot = float(np.degrees(np.arctan2(M[1, 0], M[0, 0])))
    res.append({"i": i, "M": M.tolist(), "s": s, "rot": rot, "tx": float(M[0, 2]), "ty": float(M[1, 2]),
                "inl": int(inl.sum()), "good": len(good), "err_med": float(np.median(err)), "err_p90": float(np.percentile(err, 90))})
    prev = M
    if i % 12 == 0 or i == n - 1:
        r = res[-1]
        print(f"{i:3d} t={i/24:5.2f} s={r['s']:.5f} rot={r['rot']:+.4f} tx={r['tx']:+7.2f} ty={r['ty']:+7.2f} "
              f"inl={r['inl']}/{r['good']} err med={r['err_med']:.3f} p90={r['err_p90']:.3f}")

json.dump(res, open(out_json, "w"))
