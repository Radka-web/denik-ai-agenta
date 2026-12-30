"""Podklad pro render.py z výchozího obrázku: první snímek klipu z Omni (poškozené texty) + rámečky textů
převzaté z výchozího obrázku (správné texty). Vyrovnání obrázek -> snímek 0 ze SIFT (mimo fotku), tón v každém
rámečku dorovnaný na okolí (medián rozdílu v prstenci 3 px), okraj prolnutý přes 2 px.
Výstup do složky podkladu: podklad_novy.png, inkoust_stary.png, inkoust_novy.png, oblasti.json, kontrola_podkladu.png.
Použití: python podklad_z_obrazku.py snimek0.png vychozi.jpg oblasti_vstup.json vystupni_slozka"""
import sys
import json
import cv2
import numpy as np

SNIMEK0, VYCHOZI, OBLASTI, OUT = sys.argv[1:5]
FOTO = (345, 140, 925, 475)   # fotka v příspěvku (z vyrovnání vyloučena)
OKRAJ, PROLNUTI, PRSTEN = 2, 2, 3


def lum(img):
    return img[..., 0] * 0.114 + img[..., 1] * 0.587 + img[..., 2] * 0.299


P0 = cv2.imread(SNIMEK0).astype(np.float32)
A = cv2.imread(VYCHOZI).astype(np.float32)
h, w = P0.shape[:2]

# vyrovnání výchozího obrázku na snímek 0
g0, ga = cv2.cvtColor(P0.astype(np.uint8), cv2.COLOR_BGR2GRAY), cv2.cvtColor(A.astype(np.uint8), cv2.COLOR_BGR2GRAY)
m = np.full(g0.shape, 255, np.uint8)
m[FOTO[1]:FOTO[3], FOTO[0]:FOTO[2]] = 0
sift = cv2.SIFT_create(nfeatures=4000)
ka, da = sift.detectAndCompute(ga, m)
k0, d0 = sift.detectAndCompute(g0, m)
good = [x for x, y in (z for z in cv2.BFMatcher().knnMatch(da, d0, k=2) if len(z) == 2) if x.distance < 0.75 * y.distance]
pa = np.float32([ka[x.queryIdx].pt for x in good])
p0 = np.float32([k0[x.trainIdx].pt for x in good])
M, inl = cv2.estimateAffinePartial2D(pa, p0, method=cv2.RANSAC, ransacReprojThreshold=1.0)
print(f"vyrovnání: s={np.hypot(M[0, 0], M[1, 0]):.5f} tx={M[0, 2]:+.2f} ty={M[1, 2]:+.2f} inliery {int(inl.sum())}/{len(good)}")
Aw = cv2.warpAffine(A, M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)

P1 = P0.copy()
ink_s = np.zeros((h, w), np.float32)
ink_n = np.zeros((h, w), np.float32)
oblasti = []
for o in json.load(open(OBLASTI)):
    x0, y0, x1, y1 = o["box"]
    q = (M[:, :2] @ np.array([[x0, y0], [x1, y1]], float).T).T + M[:, 2]
    x0, y0 = int(np.floor(q[0, 0])) - OKRAJ, int(np.floor(q[0, 1])) - OKRAJ
    x1, y1 = int(np.ceil(q[1, 0])) + OKRAJ, int(np.ceil(q[1, 1])) + OKRAJ
    # prstenec kolem rámečku: tón výchozího obrázku dorovnat na snímek 0
    ram = np.zeros((h, w), bool)
    ram[y0 - PRSTEN:y1 + PRSTEN, x0 - PRSTEN:x1 + PRSTEN] = True
    ram[y0:y1, x0:x1] = False
    posun = np.median(P0[ram] - Aw[ram], axis=0)
    # prolnutí přes PROLNUTI px u okraje rámečku
    vaha = np.ones((y1 - y0, x1 - x0), np.float32)
    for k in range(PROLNUTI):
        f = (k + 1) / (PROLNUTI + 1)
        vaha[k, :] = np.minimum(vaha[k, :], f); vaha[-1 - k, :] = np.minimum(vaha[-1 - k, :], f)
        vaha[:, k] = np.minimum(vaha[:, k], f); vaha[:, -1 - k] = np.minimum(vaha[:, -1 - k], f)
    novy = Aw[y0:y1, x0:x1] + posun
    P1[y0:y1, x0:x1] = vaha[..., None] * novy + (1 - vaha[..., None]) * P0[y0:y1, x0:x1]
    bg = np.median(P0[ram], axis=0)
    lb = float(lum(bg[None, None, :])[0, 0])
    ink_s[y0:y1, x0:x1] = np.maximum(ink_s[y0:y1, x0:x1], np.clip((lb - lum(P0[y0:y1, x0:x1])) / 60.0, 0, 1))
    ink_n[y0:y1, x0:x1] = np.maximum(ink_n[y0:y1, x0:x1], np.clip((lb - lum(P1[y0:y1, x0:x1])) / 60.0, 0, 1))
    oblasti.append({"jmeno": o["jmeno"], "box": [x0, y0, x1, y1], "pozadi": bg.tolist(), "rezim": "maska"})
    d = np.abs(P1[y0:y1, x0:x1] - P0[y0:y1, x0:x1]).max(axis=2)
    print(f"{o['jmeno']:9s} rámeček {[x0, y0, x1, y1]} posun tónu {posun.round(1)} změna proti snímku 0: průměr {d.mean():5.1f}")

cv2.imwrite(f"{OUT}/podklad_novy.png", np.clip(P1 + 0.5, 0, 255).astype(np.uint8))
cv2.imwrite(f"{OUT}/inkoust_stary.png", (ink_s * 255).astype(np.uint8))
cv2.imwrite(f"{OUT}/inkoust_novy.png", (ink_n * 255).astype(np.uint8))
json.dump(oblasti, open(f"{OUT}/oblasti.json", "w"), ensure_ascii=False, indent=1)
z = lambda img, a, b: cv2.resize(np.clip(img[a:b, 345:930], 0, 255).astype(np.uint8), None, fx=1.6, fy=1.6, interpolation=cv2.INTER_CUBIC)
cv2.imwrite(f"{OUT}/kontrola_podkladu.png", np.vstack([z(P0, 20, 140), z(P1, 20, 140), np.zeros((6, 936, 3), np.uint8), z(P0, 480, 705), z(P1, 480, 705)]))
