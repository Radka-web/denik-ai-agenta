"""Diagnostika: o kolik se skutečné rámečky textů v klipu odchylují od globálního pohybu kamery.
Pro vybrané snímky a každý rámeček: výřez snímku 0 posunutý globálním M, hledání posunu (dx, dy) a měřítka,
které nejlépe sedí na skutečný snímek (matchTemplate na hranách)."""
import sys
import json
import subprocess
import cv2
import numpy as np

VIDEO, PAR, OBL = sys.argv[1:4]
casy = [int(x) for x in sys.argv[4].split(",")]
par = json.load(open(PAR))
obl = json.load(open(OBL))
p = subprocess.run(["ffmpeg", "-v", "error", "-i", VIDEO, "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True)
fr = np.frombuffer(p.stdout, np.uint8).reshape(-1, 720, 1280).astype(np.float32)
P0 = fr[0]
hrany = lambda g: cv2.GaussianBlur(np.abs(cv2.Sobel(g, cv2.CV_32F, 1, 0)) + np.abs(cv2.Sobel(g, cv2.CV_32F, 0, 1)), (0, 0), 1.0)
for t in casy:
    M = np.array(par["M"][t])
    W0 = cv2.warpAffine(P0, M, (1280, 720), flags=cv2.INTER_LINEAR)
    radek = []
    for o in obl:
        x0, y0, x1, y1 = o["box"]
        q = (M[:, :2] @ np.array([[x0, y0], [x1, y1]], float).T).T + M[:, 2]
        X0, Y0, X1, Y1 = int(q[0, 0]), int(q[0, 1]), int(q[1, 0]), int(q[1, 1])
        if X0 < 25 or Y0 < 25 or X1 > 1255 or Y1 > 695:
            radek.append(f"{o['jmeno']}:mimo"); continue
        tmpl = hrany(W0[Y0:Y1, X0:X1])
        okno = hrany(fr[t][Y0 - 20:Y1 + 20, X0 - 20:X1 + 20])
        r = cv2.matchTemplate(okno, tmpl, cv2.TM_CCOEFF_NORMED)
        _, mx, _, loc = cv2.minMaxLoc(r)
        radek.append(f"{o['jmeno']}:({loc[0] - 20:+d},{loc[1] - 20:+d}) {mx:.2f}")
    print(f"{t:3d} t={t/24:4.1f}s  " + "  ".join(radek))
