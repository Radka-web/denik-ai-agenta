"""Jedna dráha pohybu stránky (lišta a komentář jedou tuze, liší se o 0,1 px) a vzhled rozhraní po snímcích:
rozostření sigma a jas a*x+b proti referenčnímu snímku 152, robustně (postava se vyřadí jako odlehlé pixely).
Výstup parametry.json pro snímky 0-182."""
import sys
import json
import subprocess
import cv2
import numpy as np

SRC, REF_N, OUT = sys.argv[1], int(sys.argv[2]), sys.argv[3]
W, H, N = 1280, 720, 183
ok = lambda r: r is not None and abs(r["s"] - 1) < 0.01 and r["inl"] >= 20
A = json.load(open("pohyb_lista.json"))
B = json.load(open("pohyb_koment.json"))

tx, ty, wsum = np.zeros(N), np.zeros(N), np.zeros(N)
for P in (A, B):
    for i in range(N):
        if ok(P[i]):
            w = np.sqrt(P[i]["inl"])
            tx[i] += w * P[i]["tx"]
            ty[i] += w * P[i]["ty"]
            wsum[i] += w
platne = wsum > 0
tx[platne] /= wsum[platne]
ty[platne] /= wsum[platne]
idx = np.where(platne)[0]
posledni = idx[-1]
# za koncem měření: lineárně podle posledních 4 snímků (komentář odjíždí nahoru)
v = (ty[posledni] - ty[posledni - 4]) / 4
for i in range(posledni + 1, N):
    ty[i] = ty[posledni] + v * (i - posledni)
    tx[i] = tx[posledni]
# lehké vyhlazení šumu měření (klouzavý polynom 2. řádu přes 5 snímků), pohyb zůstává
def sg(x, k=5):
    h = k // 2
    pad = np.pad(x, h, mode="edge")
    c = np.linalg.pinv(np.vander(np.arange(-h, h + 1), 3))[-1]
    return np.array([c @ pad[j:j + k] for j in range(len(x))])
# vyhlazení by při prudkém zrychlení stránky uhýbalo až o 2,2 px; šum měření je ~0,2 px, proto přímo měření
tx_h, ty_h = tx, ty
print(f"měřeno {platne.sum()} snímků ({idx[0]}-{posledni})")

p = subprocess.run(["ffmpeg", "-v", "error", "-i", SRC, "-vf", "select=lte(n\\,182)", "-vsync", "0",
                    "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True, check=True)
fr = np.frombuffer(p.stdout, np.uint8).reshape(-1, H, W, 3)
P0 = fr[REF_N].astype(np.float32)
UI = (20, 76, 1260, 285)  # lišta + komentář v referenci
sig_grid = np.arange(0.0, 2.01, 0.1)
sig, a, b = np.zeros(N), np.ones(N), np.zeros(N)
for i in range(N):
    M = np.float32([[1, 0, tx_h[i]], [0, 1, ty_h[i]]])
    X0, X1 = UI[0], UI[2]
    Y0, Y1 = int(max(8, UI[1] + ty_h[i])), int(min(H - 8, UI[3] + ty_h[i]))
    if Y1 - Y0 < 12:
        sig[i], a[i], b[i] = np.nan, np.nan, np.nan
        continue
    W0 = cv2.warpAffine(P0, M, (W, H), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REPLICATE)
    C = fr[i][Y0:Y1, X0:X1].astype(np.float32).mean(2).ravel()
    best = None
    for s in sig_grid:
        Bk = (cv2.GaussianBlur(W0[Y0 - 6:Y1 + 6, X0 - 6:X1 + 6], (0, 0), s) if s > 0 else W0[Y0 - 6:Y1 + 6, X0 - 6:X1 + 6])[6:-6, 6:-6].mean(2).ravel()
        wgt = (np.abs(Bk - C) < 15).astype(np.float32) + 0.02  # start z „beze změny“: postava nestrhne první odhad
        for _ in range(4):
            Am = np.stack([Bk, np.ones_like(Bk)], 1) * wgt[:, None]
            a_, b_ = np.linalg.lstsq(Am, C * wgt, rcond=None)[0]
            r = np.abs(a_ * Bk + b_ - C)
            wgt = (r < 15).astype(np.float32) + 0.02
        e = float(np.mean(np.minimum(r, 15)))
        if best is None or e < best[0]:
            best = (e, s, a_, b_, float((r > 15).mean()))
    e, sig[i], a[i], b[i], odl = best
    if i % 12 == 0 or i in (150, 152, 156, 160, 170, 174):
        print(f"{i:3d} ty={ty_h[i]:+8.2f} sigma={sig[i]:.1f} a={a[i]:.3f} b={b[i]:+6.1f} chyba={e:.2f} odlehlé={odl*100:4.1f} %")

# vyhladit vzhled v čase (medián 5), díry podle sousedů
def hladit(x):
    x = x.copy()
    nn = np.isnan(x)
    x[nn] = np.interp(np.where(nn)[0], np.where(~nn)[0], x[~nn])
    pad = np.pad(x, 2, mode="edge")
    return np.array([np.median(pad[j:j + 5]) for j in range(len(x))])
json.dump({"M": [[[1, 0, float(tx_h[i])], [0, 1, float(ty_h[i])]] for i in range(N)],
           "sigma": hladit(sig).tolist(), "a": hladit(a).tolist(), "b": hladit(b).tolist(),
           "sigma_raw": sig.tolist(), "ty_raw": ty.tolist(), "mereno": platne.tolist()}, open(OUT, "w"))
