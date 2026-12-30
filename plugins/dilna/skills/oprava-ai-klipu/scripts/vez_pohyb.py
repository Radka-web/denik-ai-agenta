"""Skleněná věž v pozadí: čisté pozadí ze snímku 36 (billboard a lampy vymazané), pohyb billboardu 36 -> t
(podobnost ze SIFT na rámu, lampách a konstrukci) a pohyb vzdáleného pozadí (bílé domy vpravo) kvůli paralaxe."""
import sys
import json
import cv2
import numpy as np

W = sys.argv[1]
fr = np.load(f"{W}/budova/snimky.npy", mmap_mode="r")
REF = 36
P0 = np.array(fr[REF]).astype(np.float32)

# billboard ve snímku 36 (rám, boční hloubka, lampy, plošina, sloup) - velkoryse
bb = np.zeros((720, 1280), np.uint8)
cv2.fillPoly(bb, [np.array([[440, 196], [812, 220], [818, 440], [398, 440], [398, 378], [440, 378]], np.int32)], 1)
for (x0, y0, x1, y1) in [(505, 166, 538, 210), (585, 182, 612, 214), (660, 185, 690, 218), (735, 190, 768, 224), (424, 210, 450, 236), (606, 430, 658, 482)]:
    bb[y0:y1, x0:x1] = 1
bb = cv2.dilate(bb, np.ones((7, 7), np.uint8))
ikona = np.zeros_like(bb)
ikona[432:462, 872:912] = 1   # ikona zvuku FB přehrávače (statická, nepatří k pozadí)
FOTO = (348, 141, 922, 473)

sift = cv2.SIFT_create(nfeatures=3000)
bf = cv2.BFMatcher(cv2.NORM_L2)
g0 = cv2.cvtColor(np.array(fr[REF]), cv2.COLOR_BGR2GRAY)
# body jen na billboardu, mimo jeho plátno (tam létá komár a mění se obloha)
platno = np.zeros_like(bb)
cv2.fillPoly(platno, [np.array([[470, 220], [796, 236], [798, 384], [466, 378]], np.int32)], 1)
maska_bb = ((bb > 0) & (platno == 0)).astype(np.uint8) * 255
k0, d0 = sift.detectAndCompute(g0, maska_bb)
print("body na billboardu ve snímku 36:", len(k0))

vysl = {}
for t in range(24, 240):
    g = cv2.cvtColor(np.array(fr[t]), cv2.COLOR_BGR2GRAY)
    m = np.zeros_like(g)
    m[FOTO[1]:FOTO[3], FOTO[0]:FOTO[2]] = 255
    k1, d1 = sift.detectAndCompute(g, m)
    if d1 is None or len(k1) < 10:
        continue
    mt = bf.knnMatch(d0, d1, k=2)
    good = [a for a, b in (x for x in mt if len(x) == 2) if a.distance < 0.75 * b.distance]
    if len(good) < 12:
        continue
    p0 = np.float32([k0[a.queryIdx].pt for a in good])
    p1 = np.float32([k1[a.trainIdx].pt for a in good])
    M, inl = cv2.estimateAffinePartial2D(p0, p1, method=cv2.RANSAC, ransacReprojThreshold=2.5, maxIters=5000, confidence=0.999)
    if M is None:
        continue
    n = int(inl.sum())
    s = float(np.hypot(M[0, 0], M[1, 0]))
    vysl[t] = {"M": M.tolist(), "inl": n, "s": s}
    if t % 12 == 0 or t in (40, 44, 48, 52, 56):
        print(f"{t:3d} t={t/24:5.2f}s billboard: s={s:.3f} tx={M[0,2]:+7.1f} ty={M[1,2]:+7.1f} inliery={n}/{len(good)}")

json.dump(vysl, open(f"{W}/budova/pohyb_billboard.json", "w"))

