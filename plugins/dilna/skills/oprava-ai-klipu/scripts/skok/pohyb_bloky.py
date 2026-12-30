"""Pohyb dvou částí rozhraní (lišta s Like, komentář) vůči referenčnímu snímku 152: SIFT jen uvnitř části,
podobnost RANSAC 1,5 px. Hledá se v okně kolem předpovědi z předchozího snímku (stránka jede nahoru).
Výstup pohyb_<blok>.json: po snímcích M (ref -> snímek), počet inlierů, chyba."""
import sys
import json
import subprocess
import cv2
import numpy as np

SRC, REF_N = sys.argv[1], int(sys.argv[2])
W, H = 1280, 720
BLOKY = {  # obdélník v referenčním snímku, rozsah snímků, kde může být vidět
    "lista": ((20, 76, 1260, 142), range(0, 168)),
    "koment": ((20, 162, 1260, 285), range(36, 178)),
}

p = subprocess.run(["ffmpeg", "-v", "error", "-i", SRC, "-vf", "select=lte(n\\,182)", "-vsync", "0",
                    "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True, check=True)
fr = np.frombuffer(p.stdout, np.uint8).reshape(-1, H, W, 3)
gray = [cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in fr]
sift = cv2.SIFT_create(nfeatures=3000, contrastThreshold=0.02)
bf = cv2.BFMatcher(cv2.NORM_L2)

for jmeno, ((x0, y0, x1, y1), rozsah) in BLOKY.items():
    m0 = np.zeros((H, W), np.uint8)
    m0[y0:y1, x0:x1] = 255
    k0, d0 = sift.detectAndCompute(gray[REF_N], m0)
    print(f"== {jmeno}: {len(k0)} bodů v referenci")
    res = {}
    # od reference oběma směry, předpověď = předchozí odhad
    for smer in (range(REF_N, rozsah.stop), range(REF_N - 1, rozsah.start - 1, -1)):
        prev = np.array([[1, 0, 0], [0, 1, 0]], np.float64)
        for i in smer:
            if i < 0 or i >= len(fr):
                continue
            c = (prev[:, :2] @ np.array([[x0, y0], [x1, y1]], float).T).T + prev[:, 2]
            Y0, Y1 = int(max(0, c[0, 1] - 60)), int(min(H, c[1, 1] + 60))
            if Y1 - Y0 < 20:
                res[i] = None
                continue
            mi = np.zeros((H, W), np.uint8)
            mi[Y0:Y1, :] = 255
            ki, di = sift.detectAndCompute(gray[i], mi)
            if di is None or len(ki) < 8:
                res[i] = None
                continue
            good = [m for m, nn in (mm for mm in bf.knnMatch(d0, di, k=2) if len(mm) == 2) if m.distance < 0.8 * nn.distance]
            if len(good) < 8:
                res[i] = None
                continue
            p0 = np.float32([k0[m.queryIdx].pt for m in good])
            pi = np.float32([ki[m.trainIdx].pt for m in good])
            M, inl = cv2.estimateAffinePartial2D(p0, pi, method=cv2.RANSAC, ransacReprojThreshold=1.5, maxIters=5000, confidence=0.999)
            if M is None or inl.sum() < 10:
                res[i] = None
                continue
            inl = inl.ravel().astype(bool)
            err = np.linalg.norm((M[:, :2] @ p0[inl].T).T + M[:, 2] - pi[inl], axis=1)
            res[i] = {"M": M.tolist(), "inl": int(inl.sum()), "good": len(good), "err": float(np.median(err)),
                      "s": float(np.hypot(M[0, 0], M[1, 0])), "tx": float(M[0, 2]), "ty": float(M[1, 2])}
            prev = M
    out = [res.get(i) for i in range(len(fr))]
    json.dump(out, open(f"pohyb_{jmeno}.json", "w"))
    for i in list(rozsah)[::8] + [rozsah.stop - 1]:
        r = out[i]
        print(f"  {i:3d}: " + ("-" if r is None else f"s={r['s']:.4f} tx={r['tx']:+7.2f} ty={r['ty']:+8.2f} inl={r['inl']:3d}/{r['good']:3d} err={r['err']:.2f}"))
