"""Vlastní posun spodního bloku rozhraní (reakce, tlačítka, komentář) proti pohybu kamery: Omni při přibližování
roztahuje fotku a spodní blok se posouvá jako celek. Pro každý snímek: viditelné rámečky spodní skupiny,
šablona = snímek 0 posunutý kamerou, hledání (dx, dy) na hranách se subpixelovým dorovnáním, medián přes rámečky
se shodou > 0,85, pak vyhlazení v čase. Výsledek se zapíše do parametry.json jako "posun_spodek"."""
import sys
import json
import subprocess
import cv2
import numpy as np

VIDEO, PAR, OBL = sys.argv[1:4]
HLAVA = {"jmeno", "datum", "prispevek"}
par = json.load(open(PAR))
obl = [o for o in json.load(open(OBL)) if o["jmeno"] not in HLAVA]
p = subprocess.run(["ffmpeg", "-v", "error", "-i", VIDEO, "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True)
fr = np.frombuffer(p.stdout, np.uint8).reshape(-1, 720, 1280).astype(np.float32)
n = len(fr)
hrany = lambda g: cv2.GaussianBlur(np.abs(cv2.Sobel(g, cv2.CV_32F, 1, 0)) + np.abs(cv2.Sobel(g, cv2.CV_32F, 0, 1)), (0, 0), 1.0)
SX, SY = 8, 30   # rozsah hledání


def subpix(r, x, y):
    def para(a, b, c):
        d = a - 2 * b + c
        return 0.0 if abs(d) < 1e-6 else 0.5 * (a - c) / d
    dx = para(r[y, x - 1], r[y, x], r[y, x + 1]) if 0 < x < r.shape[1] - 1 else 0.0
    dy = para(r[y - 1, x], r[y, x], r[y + 1, x]) if 0 < y < r.shape[0] - 1 else 0.0
    return x + dx, y + dy


mer = np.full((n, 2), np.nan)
pocty = np.zeros(n, int)
for t in range(n):
    M = np.array(par["M"][t])
    W0 = cv2.warpAffine(fr[0], M, (1280, 720), flags=cv2.INTER_LINEAR)
    vys = []
    for o in obl:
        x0, y0, x1, y1 = o["box"]
        q = (M[:, :2] @ np.array([[x0, y0], [x1, y1]], float).T).T + M[:, 2]
        X0, Y0, X1, Y1 = int(q[0, 0]), int(q[0, 1]), int(q[1, 0]), int(q[1, 1])
        # jen viditelná část (posun může být až +SY dolů)
        X0, X1 = max(X0, SX + 2), min(X1, 1280 - SX - 2)
        Y0, Y1 = max(Y0, SY + 2), min(Y1, 720 - SY - 2)
        if X1 - X0 < 30 or Y1 - Y0 < 12:
            continue
        tmpl = hrany(W0[Y0:Y1, X0:X1])
        if tmpl.std() < 2:
            continue
        okno = hrany(fr[t][Y0 - SY:Y1 + SY, X0 - SX:X1 + SX])
        r = cv2.matchTemplate(okno, tmpl, cv2.TM_CCOEFF_NORMED)
        _, mx, _, loc = cv2.minMaxLoc(r)
        if mx < 0.85:
            continue
        x, y = subpix(r, loc[0], loc[1])
        vys.append((x - SX, y - SY))
    if vys:
        mer[t] = np.median(np.array(vys), axis=0)
        pocty[t] = len(vys)

ok = ~np.isnan(mer[:, 0])
print(f"změřeno {ok.sum()} z {n} snímků")
# doplnit chybějící interpolací, vyhladit klouzavým mediánem 5 a polynomem 2. řádu přes 15 snímků
ts = np.arange(n)
for k in range(2):
    mer[~ok, k] = np.interp(ts[~ok], ts[ok], mer[ok, k])
from numpy.lib.stride_tricks import sliding_window_view
med = np.median(sliding_window_view(np.pad(mer, ((2, 2), (0, 0)), mode="edge"), 5, axis=0), axis=-1)
hl = np.empty_like(med)
for j in range(n):
    lo, hi = max(0, j - 4), min(n, j + 5)
    for k in range(2):
        hl[j, k] = np.polyfit(ts[lo:hi] - j, med[lo:hi, k], 2)[-1]
hl[0] = 0.0
odch = np.abs(hl - mer).max(axis=1)
print(f"vyhlazení proti měření: medián {np.median(odch):.2f} px, p95 {np.percentile(odch, 95):.2f}, max {odch.max():.2f} (snímek {odch.argmax()})")
print("snímky 44-66 (měřeno dy / vyhlazeno dy):", [(t, round(float(mer[t, 1]), 1), round(float(hl[t, 1]), 1)) for t in range(44, 67, 2)])
for t in list(range(0, n, 12)) + [n - 1]:
    print(f"{t:3d} t={t/24:4.1f}s  změřeno {mer[t].round(2)} ({pocty[t]} rámečků)  vyhlazeno {hl[t].round(2)}")
par["posun_spodek"] = hl.tolist()
json.dump(par, open(PAR, "w"))
