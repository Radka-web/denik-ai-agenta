"""Skládání (převzato z klipu d9977c93, zde 6414dad4 na výšku) (skok z příspěvku), podle ověřeného render.py z linky komár 337f6296:
podklad P0 (vyčištěný snímek 152) i nový P1 se posouvají s dráhou stránky, rozostří a ztlumí po snímcích;
v oblastech textu stín z poměru jasu na čistém pozadí a maska postavy (rozdíl tolerantní k posunu 1 px,
viditelný i po rozmazání); výstup = postava z originálu + nový text se stínem. Skládá se v YUV.
Časová osa = klip_bez_ahoj_navrh: snímky originálu 0-182 opravené, pak 408-479 beze změny, zvuk z navrhu.
Použití: render_stranka.py original20.mp4 parametry.json podklad ref152_cisty.png zvuk.mp4 vystup.mp4 video|ladeni [snímky]"""
import os
import sys
import json
import subprocess
import cv2
import numpy as np

SRC, PAR, PODKLAD, REF, ZVUK, OUT, REZIM = sys.argv[1:8]
LADIT = [int(x) for x in sys.argv[8].split(",")] if len(sys.argv) > 8 else []
W_, H_ = 720, 1280
POSLEDNI_OPRAVENY = int(os.environ.get("POSLEDNI", 182))
# konec za opravenými snímky: výchozí detail z originálu 408-479, jinak jiný klip (TAIL_SRC, TAIL_OD, TAIL_DO)
TAIL_SRC = os.environ.get("TAIL_SRC", SRC)
DETAIL_OD, DETAIL_DO = int(os.environ.get("TAIL_OD", 408)), int(os.environ.get("TAIL_DO", 480))

par = json.load(open(PAR))
oblasti = json.load(open(f"{PODKLAD}/oblasti.json"))
# zpřesnění polohy po oblastech (ECC, zpresneni.py): vyhlazený medián 5 snímků, chybějící doplněné
ZPR = {}
if os.path.exists("zpresneni.json"):
    for jm, v in json.load(open("zpresneni.json")).items():
        n = len(v)
        arr = np.array([d if d is not None else [np.nan, np.nan] for d in v], float)
        for c in range(2):
            ok = ~np.isnan(arr[:, c])
            arr[:, c] = np.interp(np.arange(n), np.where(ok)[0], arr[ok, c]) if ok.any() else 0.0
            pad = np.pad(arr[:, c], 2, mode="edge")
            arr[:, c] = [np.median(pad[j:j + 5]) for j in range(n)]
        ZPR[jm] = arr
P0 = cv2.imread(REF).astype(np.float32)
P1 = cv2.imread(f"{PODKLAD}/podklad_novy.png").astype(np.float32)
ink_s = cv2.imread(f"{PODKLAD}/inkoust_stary.png", 0).astype(np.float32) / 255
ink_n = cv2.imread(f"{PODKLAD}/inkoust_novy.png", 0).astype(np.float32) / 255
pismo0 = ((ink_s > 0.08) | (ink_n > 0.08)).astype(np.uint8)
barevne0 = cv2.imread(f"{PODKLAD}/stare_barevne.png", 0).astype(np.float32) / 255
pozadi0 = (1 - cv2.dilate(pismo0, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))).astype(np.float32)

ELL = lambda k: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
# maska postavy: okolí těla (DIL), práh rozdílu po rozmazání (PRAH_LP), tenké silné tahy (SILNE), svislé dotažení (SVISLE)
DIL, PRAH_LP = int(os.environ.get("DIL", 35)), float(os.environ.get("PRAH_LP", 12))
SILNE, SVISLE = float(os.environ.get("SILNE", 90)), int(os.environ.get("SVISLE", 9))
KY = 219 / 255 * np.array([0.114, 0.587, 0.299])
KU = 224 / 255 * np.array([0.5, -0.331264, -0.168736])
KV = 224 / 255 * np.array([-0.081312, -0.418688, 0.5])


def lum(img):
    return img[..., 0] * 0.114 + img[..., 1] * 0.587 + img[..., 2] * 0.299


def normconv(v, w, s):
    return cv2.GaussianBlur(v * w, (0, 0), s), cv2.GaussianBlur(w, (0, 0), s)


def snimky(fmt, sel, zdroj=None):
    bpp = W_ * H_ * 3 if fmt == "bgr24" else W_ * H_ * 3 // 2
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", zdroj or SRC, "-vf", sel, "-vsync", "0", "-f", "rawvideo", "-pix_fmt", fmt, "-"],
                         stdout=subprocess.PIPE)
    while True:
        b = p.stdout.read(bpp)
        if len(b) < bpp:
            break
        yield b
    p.wait()


def oprav(i, orig, diag):
    out = orig.copy()
    M = np.array(par["M"][i], np.float64)
    sg, a, b = par["sigma"][i], par["a"][i], par["b"][i]
    for o in oblasti:
        x0, y0, x1, y1 = o["box"]
        M = np.array(par["M"][i], np.float64)
        if o["jmeno"] in ZPR and i < len(ZPR[o["jmeno"]]):
            M[:, 2] += ZPR[o["jmeno"]][i]
        W0 = None
        p = (M[:, :2] @ np.array([[x0, y0], [x1, y1]], float).T).T + M[:, 2]
        if p[1, 1] < 1 or p[0, 1] > H_ - 1:
            continue  # oblast je celá mimo obraz
        if W0 is None:
            W0 = cv2.warpAffine(P0, M, (W_, H_), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REPLICATE)
            W1 = cv2.warpAffine(P1, M, (W_, H_), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REPLICATE)
            Wb = cv2.warpAffine(pozadi0, M, (W_, H_), flags=cv2.INTER_LINEAR)
            Wc = cv2.warpAffine(barevne0, M, (W_, H_), flags=cv2.INTER_LINEAR)
        PAD = 24
        X0, Y0 = max(0, int(p[0, 0]) - PAD), max(0, int(p[0, 1]) - PAD)
        X1, Y1 = min(W_, int(p[1, 0]) + PAD + 1), min(H_, int(p[1, 1]) + PAD + 1)
        if Y1 - Y0 < 8:
            continue
        C = orig[Y0:Y1, X0:X1]
        B0 = a * (cv2.GaussianBlur(W0[Y0:Y1, X0:X1], (0, 0), sg) if sg > 0 else W0[Y0:Y1, X0:X1]) + b
        B1 = a * (cv2.GaussianBlur(W1[Y0:Y1, X0:X1], (0, 0), sg) if sg > 0 else W1[Y0:Y1, X0:X1]) + b
        bgm = (Wb[Y0:Y1, X0:X1] > 0.99).astype(np.float32)
        ratio = lum(C) / np.maximum(lum(B0), 1.0)
        num, den = normconv(ratio, bgm, 1.5)
        r_fill = np.where(den > 1e-3, num / np.maximum(den, 1e-3), 1.0).astype(np.float32)
        r_close = cv2.morphologyEx(r_fill, cv2.MORPH_CLOSE, ELL(31))
        teple = ((C[..., 2] / np.maximum(B0[..., 2], 1.0)) / np.maximum(C[..., 0] / np.maximum(B0[..., 0], 1.0), 0.05) > 1.12) & (ratio < 0.92)
        noha = ((r_fill / np.maximum(r_close, 1e-3) < 0.62) | (r_fill < 0.3) | teple).astype(np.uint8)
        noha = cv2.dilate(noha, ELL(5)).astype(np.float32)
        wS = bgm * (1 - noha)
        num, den = normconv(ratio, wS, 2.5)
        num2, den2 = normconv(ratio, wS, 9.0)
        S = np.where(den > 0.05, num / np.maximum(den, 1e-3), np.where(den2 > 0.02, num2 / np.maximum(den2, 1e-3), 1.0))
        S = np.clip(S, 0.3, 1.1).astype(np.float32)[..., None]
        E0, E1 = S * B0, S * B1
        Ep = cv2.copyMakeBorder(E0, 1, 1, 1, 1, cv2.BORDER_REPLICATE)
        hh, ww = C.shape[:2]
        D = np.min([np.abs(C - Ep[1 + dy:1 + dy + hh, 1 + dx:1 + dx + ww]).max(axis=2)
                    for dy in (-1, 0, 1) for dx in (-1, 0, 1)], axis=0)
        D = cv2.GaussianBlur(D, (0, 0), 0.7)
        jadro = cv2.morphologyEx((D > 45).astype(np.uint8), cv2.MORPH_OPEN, ELL(3))
        # tenké silné tahy (konce vlasů na bílé) bez zúžení, jinak je otevření smaže
        jadro = np.maximum(jadro, (D > SILNE).astype(np.uint8))
        plne = cv2.morphologyEx(jadro, cv2.MORPH_CLOSE, ELL(7)).astype(np.float32)
        okraj = cv2.dilate(plne, ELL(5)) * np.clip((D - 6) / 18.0, 0, 1)
        jadro = np.maximum(plne, okraj)
        D_lp = np.abs(cv2.GaussianBlur(C, (0, 0), 4.0) - cv2.GaussianBlur(E0, (0, 0), 4.0)).max(axis=2)
        postava = cv2.dilate((D_lp > PRAH_LP).astype(np.uint8), ELL(DIL)).astype(np.float32)
        modra = ((((C[..., 0] - C[..., 2]) > 30) & (C[..., 0] > C[..., 1] + 10))
                 | (((C[..., 2] - C[..., 0]) > 100) & (C[..., 2] > 150))).astype(np.uint8)
        bar = Wc[Y0:Y1, X0:X1] > 0.5
        oranzova = ((C[..., 2] - C[..., 0]) > 50) & (C[..., 1] > C[..., 0] + 15)
        modra = np.maximum(modra, (bar & oranzova).astype(np.uint8))
        modra = cv2.dilate(modra, ELL(3)).astype(np.float32)
        alfa = jadro * postava * (1 - modra)
        # průsvitné konce vlasů a okraje kůže: teplá barva (R nad B), jen u postavy a jen kde se snímek liší od starého obrazu
        teplo = np.clip((C[..., 2] - C[..., 0] - 8) / 25.0, 0, 1) * (lum(C) < 228) * (~bar)
        alfa = np.maximum(alfa, postava * teplo * np.clip((D - 10) / 20.0, 0, 1) * (1 - modra))
        if SVISLE > 1:  # pramen vlasů přes staré písmo: tmavé přes tmavé, rozdíl malý -> dotáhnout svisle
            alfa = np.maximum(alfa, cv2.morphologyEx(alfa, cv2.MORPH_CLOSE, np.ones((SVISLE, 1), np.uint8)) * postava)
        if os.environ.get("LADIT_RADKY") and o["jmeno"] == "komentar" and i == int(os.environ["LADIT_RADKY"]):
            for yr in (208, 214, 220, 226, 230):
                yy = int(round(yr + M[1, 2])) - Y0
                xs = slice(960 - X0, 1080 - X0)
                print(f"ref y {yr}: jadro {jadro[yy, xs].mean():.2f} postava {postava[yy, xs].mean():.2f} modra {modra[yy, xs].mean():.2f} "
                      f"teplo {teplo[yy, xs].mean():.2f} alfa {alfa[yy, xs].mean():.2f} | wr {float(np.clip(1,0,1)):.0f}")
        alfa = alfa[..., None]
        O = alfa * C + (1 - alfa) * E1
        wr = np.zeros(C.shape[:2], np.float32)
        wr[max(0, int(round(p[0, 1] - Y0 - 2.5))):max(0, int(round(p[1, 1] - Y0 + 2.5))),
           max(0, int(round(p[0, 0] - X0 - 3.5))):max(0, int(round(p[1, 0] - X0 + 3.5)))] = 1.0
        wr = cv2.GaussianBlur(wr, (0, 0), 1.5)[..., None]
        out[Y0:Y1, X0:X1] = wr * O + (1 - wr) * out[Y0:Y1, X0:X1]
        if diag is not None:
            z = lambda m: cv2.resize(np.clip(m, 0, 255).astype(np.uint8), None, fx=1, fy=1, interpolation=cv2.INTER_NEAREST)
            g = lambda m: cv2.cvtColor((np.clip(m, 0, 1) * 255).astype(np.uint8), cv2.COLOR_GRAY2BGR)
            diag.append((o["jmeno"], np.vstack([z(C), z(out[Y0:Y1, X0:X1]), z(g(alfa[..., 0]))])))
    return out


def yuv_s_rozdilem(yuv_b, delta):
    yuv = np.frombuffer(yuv_b, np.uint8)
    Y = yuv[:W_ * H_].reshape(H_, W_).astype(np.float32)
    U = yuv[W_ * H_:W_ * H_ * 5 // 4].reshape(H_ // 2, W_ // 2).astype(np.float32)
    V = yuv[W_ * H_ * 5 // 4:].reshape(H_ // 2, W_ // 2).astype(np.float32)
    dY = delta @ KY
    dU = (delta @ KU).reshape(H_ // 2, 2, W_ // 2, 2).mean(axis=(1, 3))
    dV = (delta @ KV).reshape(H_ // 2, 2, W_ // 2, 2).mean(axis=(1, 3))
    return b"".join(np.clip(np.round(P + d), 0, 255).astype(np.uint8).tobytes() for P, d in ((Y, dY), (U, dU), (V, dV)))


if REZIM == "ladeni":
    for i, bb in enumerate(snimky("bgr24", f"select=lte(n\\,{max(LADIT)})")):
        if i not in LADIT:
            continue
        orig = np.frombuffer(bb, np.uint8).reshape(H_, W_, 3).astype(np.float32)
        diag = []
        out = oprav(i, orig, diag)
        cv2.imwrite(f"{OUT}_snimek_{i:03d}.png", np.clip(out + 0.5, 0, 255).astype(np.uint8))
        for jm, img in diag:
            cv2.imwrite(f"{OUT}_diag_{i:03d}_{jm}.png", img)
    sys.exit(0)

enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", f"{W_}x{H_}", "-r", "24",
                        "-i", "-", "-i", ZVUK, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "slow", "-crf", "16",
                        "-colorspace", "smpte170m", "-color_primaries", "bt709", "-color_trc", "iec61966-2-1",
                        "-color_range", "tv", "-c:a", "copy", "-movflags", "+faststart", OUT], stdin=subprocess.PIPE)
n = 0
sel = f"select=lte(n\\,{POSLEDNI_OPRAVENY})"
for i, (bb, yb) in enumerate(zip(snimky("bgr24", sel), snimky("yuv420p", sel))):
    orig = np.frombuffer(bb, np.uint8).reshape(H_, W_, 3).astype(np.float32)
    out = oprav(i, orig, None)
    enc.stdin.write(yuv_s_rozdilem(yb, np.clip(out, 0, 255) - orig))
    n += 1
for yb in snimky("yuv420p", f"select=between(n\\,{DETAIL_OD}\\,{DETAIL_DO - 1})", TAIL_SRC):
    enc.stdin.write(yb)
    n += 1
enc.stdin.close()
enc.wait()
print("snímků:", n, "| ffmpeg:", enc.returncode)
