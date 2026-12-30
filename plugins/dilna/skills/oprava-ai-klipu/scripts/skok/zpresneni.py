"""Zpřesnění polohy po oblastech: pro každý snímek a oblast doměří ECC (posun) mezi snímkem a posunutou referencí,
jen na pixelech, kde není postava. Výstup zpresneni.json: {oblast: [[dx, dy] po snímcích]} (v pixelech snímku)."""
import sys
import json
import subprocess
import cv2
import numpy as np

SRC, PAR, OBL, REF, OUT = sys.argv[1:6]
W, H = 720, 1280
par = json.load(open(PAR))
obl = json.load(open(OBL))
N = len(par["M"])
P0 = cv2.imread(REF).astype(np.float32)
p = subprocess.run(["ffmpeg", "-v", "error", "-i", SRC, "-vf", f"select=lte(n\\,{N - 1})", "-vsync", "0",
                    "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True, check=True)
fr = np.frombuffer(p.stdout, np.uint8).reshape(-1, H, W, 3)
vysl = {o["jmeno"]: [] for o in obl}
for i in range(N):
    M = np.array(par["M"][i], np.float64)
    sg, a, b = par["sigma"][i], par["a"][i], par["b"][i]
    W0 = cv2.warpAffine(P0, M, (W, H), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REPLICATE)
    W0 = a * (cv2.GaussianBlur(W0, (0, 0), sg) if sg > 0 else W0) + b
    for o in obl:
        x0, y0, x1, y1 = o["box"]
        q = (M[:, :2] @ np.array([[x0, y0], [x1, y1]], float).T).T + M[:, 2]
        X0, Y0 = int(max(0, q[0, 0] - 6)), int(max(0, q[0, 1] - 6))
        X1, Y1 = int(min(W, q[1, 0] + 6)), int(min(H, q[1, 1] + 6))
        if Y1 - Y0 < 16 or X1 - X0 < 40:
            vysl[o["jmeno"]].append(None)
            continue
        C = fr[i][Y0:Y1, X0:X1].astype(np.float32).mean(2)
        E = W0[Y0:Y1, X0:X1].mean(2)
        # postava: rozdíl viditelný i po rozmazání -> ven z měření
        D = np.abs(cv2.GaussianBlur(C, (0, 0), 4) - cv2.GaussianBlur(E, (0, 0), 4))
        maska = (cv2.dilate((D > 15).astype(np.uint8), np.ones((9, 9), np.uint8)) == 0).astype(np.uint8)
        tah = (E < 200).astype(np.uint8)   # písmo v referenci
        if (maska * tah).sum() < 150:      # málo viditelného písma
            vysl[o["jmeno"]].append(None)
            continue
        warp = np.eye(2, 3, dtype=np.float32)
        try:
            _, warp = cv2.findTransformECC(E, C, warp, cv2.MOTION_TRANSLATION,
                                           (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 100, 1e-5), maska, 3)
            dx, dy = float(warp[0, 2]), float(warp[1, 2])
            vysl[o["jmeno"]].append([dx, dy] if abs(dx) < 6 and abs(dy) < 6 else None)
        except cv2.error:
            vysl[o["jmeno"]].append(None)
json.dump(vysl, open(OUT, "w"))
for jm, v in vysl.items():
    ok = [(i, d) for i, d in enumerate(v) if d is not None]
    big = [(i, round(d[0], 1), round(d[1], 1)) for i, d in ok if abs(d[0]) > 1.0 or abs(d[1]) > 1.0]
    print(f"{jm}: změřeno {len(ok)}/{N}; posun nad 1 px v {len(big)} snímcích: {big[:20]}")
