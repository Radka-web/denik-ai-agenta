"""Dráha karty (podobnost: měřítko, posun) a vzhled po snímcích proti referenčnímu snímku 0 (klip 6414dad4, 720x1280).
Měření s málo shodami (rychlý odjezd, postava přes kartu) se vyhladí, za koncem měření se pohyb prodlouží trendem.
Výstup parametry.json."""
import sys
import json
import subprocess
import cv2
import numpy as np

SRC, OUT = sys.argv[1], sys.argv[2]
W, H, N = 720, 1280, 132  # karta je vidět do snímku 131, na 132 střih do světlého studia
P = json.load(open("pohyb_karta.json"))
ok = lambda r: r is not None and abs(r["s"] - 1) < 0.12 and r["inl"] >= 20
idx = np.array([i for i in range(N) if ok(P[i])])
wts = np.array([np.sqrt(P[i]["inl"]) for i in idx])
# vyhlazují se polohy dvou bodů karty (levý a pravý okraj ve výšce textu), ne parametry zvlášť:
# chyby měřítka a posunu se navzájem ruší, střed karty drží na 1-2 px
A, B = np.array([24.0, 825.0]), np.array([696.0, 825.0])
pa = np.array([np.array(P[i]["M"])[:, :2] @ A + np.array(P[i]["M"])[:, 2] for i in idx])
pb = np.array([np.array(P[i]["M"])[:, :2] @ B + np.array(P[i]["M"])[:, 2] for i in idx])
def vyhlad(arr):
    out = arr.copy()
    for k, i in enumerate(idx):
        if P[i]["inl"] >= 120:
            continue
        o = [j for j in range(len(idx)) if abs(idx[j] - i) <= 3]
        for c in range(2):
            out[k, c] = np.polyval(np.polyfit(idx[o] - i, arr[o, c], 2, w=wts[o]), 0)
    return out
pa_h, pb_h = vyhlad(pa), vyhlad(pb)
print(f"měřeno {len(idx)} snímků ({idx[0]}-{idx[-1]}); vyhlazení posunulo body karty nejvýš o "
      f"{max(np.abs(pa_h - pa).max(), np.abs(pb_h - pb).max()):.2f} px")
full_a = np.stack([np.interp(np.arange(N), idx, pa_h[:, c]) for c in range(2)], 1)
full_b = np.stack([np.interp(np.arange(N), idx, pb_h[:, c]) for c in range(2)], 1)
s_all = np.linalg.norm(full_b - full_a, axis=1) / np.linalg.norm(B - A)
tx_all = full_a[:, 0] - s_all * A[0]
ty_all = (full_a[:, 1] + full_b[:, 1]) / 2 - s_all * A[1]
M = [[[float(s_all[i]), 0.0, float(tx_all[i])], [0.0, float(s_all[i]), float(ty_all[i])]] for i in range(N)]

p = subprocess.run(["ffmpeg", "-v", "error", "-i", SRC, "-vf", f"select=lte(n\\,{N - 1})", "-vsync", "0",
                    "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True, check=True)
fr = np.frombuffer(p.stdout, np.uint8).reshape(-1, H, W, 3)
P0 = fr[0].astype(np.float32)
UI = (24, 755, 696, 893)  # karta v referenci
sig_grid = np.arange(0.0, 3.01, 0.1)
sig, a, b = np.full(N, np.nan), np.full(N, np.nan), np.full(N, np.nan)
for i in range(N):
    Mi = np.float32(M[i])
    q = (Mi[:, :2] @ np.array([[UI[0], UI[1]], [UI[2], UI[3]]], float).T).T + Mi[:, 2]
    X0, X1 = int(max(8, q[0, 0])), int(min(W - 8, q[1, 0]))
    Y0, Y1 = int(max(8, q[0, 1])), int(min(H - 8, q[1, 1]))
    if Y1 - Y0 < 12:
        continue
    W0 = cv2.warpAffine(P0, Mi, (W, H), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REPLICATE)
    C = fr[i][Y0:Y1, X0:X1].astype(np.float32).mean(2).ravel()
    best = None
    for sg in sig_grid:
        Bk = (cv2.GaussianBlur(W0[Y0 - 6:Y1 + 6, X0 - 6:X1 + 6], (0, 0), sg) if sg > 0 else W0[Y0 - 6:Y1 + 6, X0 - 6:X1 + 6])[6:-6, 6:-6].mean(2).ravel()
        wgt = (np.abs(Bk - C) < 15).astype(np.float32) + 0.02
        for _ in range(4):
            Am = np.stack([Bk, np.ones_like(Bk)], 1) * wgt[:, None]
            a_, b_ = np.linalg.lstsq(Am, C * wgt, rcond=None)[0]
            r = np.abs(a_ * Bk + b_ - C)
            wgt = (r < 15).astype(np.float32) + 0.02
        e = float(np.mean(np.minimum(r, 15)))
        if best is None or e < best[0]:
            best = (e, sg, a_, b_, float((r > 15).mean()))
    e, sig[i], a[i], b[i], odl = best
    if i % 10 == 0 or i in (95, 105, 115, 125, 130, 135):
        print(f"{i:3d} s={s_all[i]:.4f} ty={ty_all[i]:+8.2f} sigma={sig[i]:.1f} a={a[i]:.3f} b={b[i]:+6.1f} chyba={e:.2f} odlehlé={odl * 100:4.1f} %")


def hladit(x):
    x = x.copy()
    nn = np.isnan(x)
    x[nn] = np.interp(np.where(nn)[0], np.where(~nn)[0], x[~nn])
    pad = np.pad(x, 2, mode="edge")
    return np.array([np.median(pad[j:j + 5]) for j in range(len(x))])


json.dump({"M": M, "sigma": hladit(sig).tolist(), "a": hladit(a).tolist(), "b": hladit(b).tolist(), "sigma_raw": sig.tolist()}, open(OUT, "w"))
