"""Podobnost (měřítko + posun, prakticky bez rotace) ze složeného prvního snímku do snímku videa přes SIFT jen na rozhraní
(lišta a hlavička), kde postava není. Výstup .npy pro vymaz_dvojnice.py. Ověřeno 24. 10. 2026 na 035932:
53 inlierů, chyba medián 0,27 px, p95 0,77 px.
Použití: python -I transformace_ui.py prvni_snimek.png video.mp4 cislo_snimku vystup.npy  y0k y1k  y0v y1v x0v x1v
  y0k..y1k = pás rozhraní v prvním snímku (035932: 559 700), y0v..y1v, x0v..x1v = totéž ve snímku videa (60 270 300 1620)"""
import sys
import numpy as np
import cv2

komp_cesta, video, n, vystup = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
y0k, y1k, y0v, y1v, x0v, x1v = (int(v) for v in sys.argv[5:11])
cap = cv2.VideoCapture(video)
cap.set(cv2.CAP_PROP_POS_FRAMES, n)
_, snimek = cap.read()
g1 = cv2.cvtColor(cv2.imread(komp_cesta), cv2.COLOR_BGR2GRAY)
g2 = cv2.cvtColor(snimek, cv2.COLOR_BGR2GRAY)
m1 = np.zeros_like(g1); m1[y0k:y1k, :] = 255
m2 = np.zeros_like(g2); m2[y0v:y1v, x0v:x1v] = 255
s = cv2.SIFT_create(4000)
k1, d1 = s.detectAndCompute(g1, m1)
k2, d2 = s.detectAndCompute(g2, m2)
shody = [a for a, b in cv2.BFMatcher().knnMatch(d1, d2, k=2) if a.distance < 0.75 * b.distance]
p1 = np.float32([k1[a.queryIdx].pt for a in shody]); p2 = np.float32([k2[a.trainIdx].pt for a in shody])
T, inl = cv2.estimateAffinePartial2D(p1, p2, method=cv2.RANSAC, ransacReprojThreshold=1.5)
chyba = np.abs((np.c_[p1, np.ones(len(p1))] @ T.T) - p2)[inl.ravel() == 1]
print(f"shod {len(shody)}, inlierů {int(inl.sum())}, chyba medián {np.median(chyba, 0).round(2)} px, p95 {np.percentile(chyba, 95, 0).round(2)} px")
print("T =", T.round(4).tolist())
np.save(vystup, T)
