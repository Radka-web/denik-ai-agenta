"""Kontrola výstupu: 1) změny mimo textové oblasti (jen šum překódování), 2) stabilita nového textu v čase
(pás hlavičky a spodku po 12 snímcích), 3) celkový posun barev."""
import sys
import json
import subprocess
import cv2
import numpy as np

ORIG, NOVY, PAR, OBL, OUTDIR = sys.argv[1:6]
W_, H_ = 1280, 720


def cti(path):
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True, check=True)
    return np.frombuffer(p.stdout, np.uint8).reshape(-1, H_, W_, 3)


a, b = cti(ORIG), cti(NOVY)
par = json.load(open(PAR))
obl = json.load(open(OBL))
print("snímků", len(a), len(b))
mimo, uvnitr = [], []
for i in range(len(a)):
    M = np.array(par["M"][i])
    m = np.zeros((H_, W_), bool)
    for o in obl:
        x0, y0, x1, y1 = o["box"]
        p = (M[:, :2] @ np.array([[x0, y0], [x1, y1]], float).T).T + M[:, 2]
        m[max(0, int(p[0, 1]) - 8):int(p[1, 1]) + 9, max(0, int(p[0, 0]) - 9):int(p[1, 0]) + 10] = True
    d = np.abs(a[i].astype(int) - b[i].astype(int)).max(axis=2)
    mimo.append((np.percentile(d[~m], 99.9), d[~m].mean()))
    uvnitr.append(d[m].mean())
mimo = np.array(mimo)
print(f"mimo oblasti: průměrný rozdíl {mimo[:,1].mean():.2f}, p99.9 nejhorší snímek {mimo[:,0].max():.0f}")
print(f"uvnitř oblastí: průměrný rozdíl {np.mean(uvnitr):.2f}")
print("průměrná barva BGR orig vs nový:", a.reshape(-1, 3).mean(0).round(2), b.reshape(-1, 3).mean(0).round(2))
# pásy v čase: hlavička a spodek (souřadnice ve snímku t, přepočtené z karty ve snímku 0)
for nazev, (x0, y0, x1, y1), z in (("hlavicka", (360, 26, 900, 130), 1), ("spodek", (395, 484, 912, 700), 1)):
    radky = []
    for i in list(range(0, 240, 24)) + [228, 239]:
        M = np.array(par["M"][i])
        p = (M[:, :2] @ np.array([[x0, y0], [x1, y1]], float).T).T + M[:, 2]
        if nazev == "spodek" and "posun_spodek" in par:
            p = p + np.array(par["posun_spodek"][i])
        X0, Y0 = int(round(p[0, 0])), int(round(p[0, 1]))
        pad = cv2.copyMakeBorder(b[i], 300, 300, 300, 300, cv2.BORDER_CONSTANT, value=(40, 40, 40))   # mimo obraz = tmavá
        crop = pad[Y0 + 300:Y0 + 300 + (y1 - y0), X0 + 300:X0 + 300 + (x1 - x0)]
        cv2.putText(crop := crop.copy(), f"{i/24:.1f}s", (x1 - x0 - 60, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 1)
        radky.append(crop)
    cv2.imwrite(f"{OUTDIR}/cas_{nazev}.png", np.vstack(radky))
