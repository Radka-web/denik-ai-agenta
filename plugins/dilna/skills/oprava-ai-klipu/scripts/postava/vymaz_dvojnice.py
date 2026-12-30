"""Smazání dvojnice z horní fotky (24. 10. 2026). Spouštět z pracovní
složky klipu; vstupy chat2/T_komp_na_170.npy (transformace_ui.py) a agy/kreslo_prazdne.png (AGY: „remove the woman,
keep everything identical“). Konstanty OD/PLNE/DO, KX0/KX1, LISTA_* a referenční snímek 170 patří klipu 035932: přeměřit.
Klip 035932 (1920x1080, 192 snímků): na konci (od snímku 155 do 175) postava sedí ve studiu a zároveň
jsou v horní fotce vidět její kolena a ruce na liště. Pruh horní fotky nad lištou nahradí prázdné křeslo
(agy/kreslo_prazdne.png) namapované přes složený první snímek, prsty na bílém okraji lišty překryje bílá lišty.
Náběh 155..158 prolínáním; posun stránky (scroll) po snímcích z porovnání lišty a hlavičky se snímkem 170.
Použití: python -I vymaz_dvojnice.py vstup.mp4 vystup.mp4"""
import sys
import subprocess
import numpy as np
import cv2

vstup, vystup = sys.argv[1], sys.argv[2]
OD, PLNE, DO = 143, 145, 175                     # od 144 část postavy dvakrát (nahoře i ve studiu): náběh 143..145, plně do 175, od 176 střih do studia
T = np.load("chat2/T_komp_na_170.npy")           # složený první snímek (720x1280) -> video snímek 170
ZDROJ = cv2.imread("agy/kreslo_prazdne.png")     # 1024x1024, fotka bez postavy
FPS = 24
KX0, KX1 = 358, 1552                             # karta ve videu

cap = cv2.VideoCapture(vstup); sn = []
while True:
    ok, f = cap.read()
    if not ok:
        break
    sn.append(f)
H, W = sn[0].shape[:2]
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)


def deska(dy):
    """Prázdné křeslo v souřadnicích snímku, jehož stránka je o dy níž než ve snímku 170."""
    Tn = T.copy(); Tn[1, 2] += dy
    Ti = cv2.invertAffineTransform(Tn)
    X = Ti[0, 0] * xx + Ti[0, 1] * yy + Ti[0, 2]
    Y = Ti[1, 0] * xx + Ti[1, 1] * yy + Ti[1, 2]
    cx, cy = X * 736 / 720, Y * 1309 / 1280      # složený snímek -> plátno 736x1309
    sx = cx * 1024 / 736
    sy = 192 + (cy - 20) * 768 / 552             # výřez vypln(..., 736, 552, stred_y=0.75) na čtverci 1024
    d = cv2.remap(ZDROJ, sx.astype(np.float32), sy.astype(np.float32), cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
    return cv2.GaussianBlur(d, (0, 0), 1.0)      # video je měkčí než fotka


ref = sn[170]
hrana = next(y for y in range(40, 90) if ref[y, 600:1300].mean() > 235)          # první bílý řádek pod fotkou
VRCH_IKON = next(y for y in range(hrana, hrana + 60) if (ref[y, 380:1540].min(1) < 150).any())
bila = np.median(ref[hrana + 2:VRCH_IKON - 2, 700:1200].reshape(-1, 3), 0)
print("hrana fotky y =", hrana, " vrch ikon y =", VRCH_IKON, " bílá lišty", bila)

# barvy: zisk a posun po kanálech z okrajů pruhu ve snímku 170 (stolek vlevo, záclona vpravo), kde postava není
d170 = deska(0.0)
okraj = np.zeros((H, W), bool)
okraj[2:hrana - 3, KX0 + 4:KX0 + 220] = True
okraj[2:hrana - 3, KX1 - 220:KX1 - 4] = True
# regrese po pixelech srážela kontrast (Argonova fotka nesedí na pixel), proto jen průměr a rozptyl, zisk omezený
fit = []
for k in range(3):
    zdroj, cil = d170[..., k][okraj].astype(float), ref[..., k][okraj].astype(float)
    zisk = float(np.clip(cil.std() / (zdroj.std() + 1e-6), 0.8, 1.25))
    fit.append((zisk, cil.mean() - zisk * zdroj.mean()))
print("barvy (zisk, posun) B,G,R:", [(round(a, 3), round(b, 1)) for a, b in fit])
LISTA_X0, LISTA_X1 = 795, 1255                   # prázdný úsek lišty mezi „104“ a „Zobrazit přehledy“ (snímek 170)
LISTA_DOLU = 70                                  # bílá lišty pod hranou fotky; prsty sahají do +68, okraj karty je +73


def obarvi(d):
    return np.stack([np.clip(d[..., k] * fit[k][0] + fit[k][1], 0, 255) for k in range(3)], -1).astype(np.float32)


sab = cv2.cvtColor(ref, cv2.COLOR_BGR2GRAY)[70:200, 400:1520].astype(np.float32)


def posun(n):
    g = cv2.cvtColor(sn[n], cv2.COLOR_BGR2GRAY).astype(np.float32)[0:420, 300:1620]
    r = cv2.matchTemplate(g, sab, cv2.TM_CCOEFF_NORMED)
    _, _, _, loc = cv2.minMaxLoc(r)
    y = float(loc[1])
    if 0 < loc[1] < r.shape[0] - 1:              # subpixel parabolou
        a, b, c = r[loc[1] - 1, loc[0]], r[loc[1], loc[0]], r[loc[1] + 1, loc[0]]
        y += 0.5 * (a - c) / (a - 2 * b + c + 1e-9)
    return y - 70


def na_yuv(bgr):
    """BT.601, omezený rozsah (zdroj smpte170m, tv): BGR float -> Y, Cb, Cr v plném rozlišení."""
    b, g, r = bgr[..., 0], bgr[..., 1], bgr[..., 2]
    return (16 + 0.256788 * r + 0.504129 * g + 0.0979059 * b,
            128 - 0.148223 * r - 0.290993 * g + 0.439216 * b,
            128 + 0.439216 * r - 0.367788 * g - 0.0714274 * b)


def pul(a):
    return a.reshape(H // 2, 2, W // 2, 2).mean((1, 3))


# skládání ve YUV (past ze skillu oprava-ai-klipu: převod RGB tam a zpět posouvá barvy celého snímku):
# neupravené pixely zůstanou z originálních rovin, mění se jen rozdíl pod maskou
dek = subprocess.Popen(["ffmpeg", "-v", "error", "-i", vstup, "-f", "rawvideo", "-pix_fmt", "yuv420p", "-"], stdout=subprocess.PIPE)
enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", f"{W}x{H}", "-r", str(FPS),
                        "-color_range", "tv", "-colorspace", "smpte170m", "-color_primaries", "bt709", "-color_trc", "iec61966-2-1",
                        "-i", "-", "-i", vstup, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-crf", "15", "-preset", "slow",
                        "-pix_fmt", "yuv420p", "-color_range", "tv", "-colorspace", "smpte170m", "-color_primaries", "bt709",
                        "-color_trc", "iec61966-2-1", "-c:a", "copy", "-movflags", "+faststart", vystup], stdin=subprocess.PIPE)
VEL = W * H * 3 // 2
for n in range(len(sn)):
    buf = np.frombuffer(dek.stdout.read(VEL), np.uint8)
    if OD <= n <= DO:
        Y = buf[:W * H].reshape(H, W).astype(np.float32)
        U = buf[W * H:W * H * 5 // 4].reshape(H // 2, W // 2).astype(np.float32)
        V = buf[W * H * 5 // 4:].reshape(H // 2, W // 2).astype(np.float32)
        dy = posun(n)
        d = obarvi(deska(dy))
        h, v = hrana + dy, VRCH_IKON + dy
        d[int(np.floor(h)) - 1:int(np.ceil(h + LISTA_DOLU)) + 12, KX0:KX1] = bila   # bílá lišty i pod okrajem masky
        m = np.zeros((H, W), np.float32)
        m[0:int(round(v - 2)), KX0:KX1] = 1.0
        m[0:int(round(h + LISTA_DOLU)), LISTA_X0:LISTA_X1] = 1.0
        # nehet u písmene Z: do červena (R > B), písmo je modré, takže zůstane
        f = sn[n].astype(int)
        y0, y1 = int(np.floor(h)), int(np.ceil(h + 45))
        nehet = np.zeros((H, W), bool)
        nehet[y0:y1, 1232:1259] = (f[y0:y1, 1232:1259, 2] - f[y0:y1, 1232:1259, 0]) > 15
        m[cv2.dilate(nehet.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0] = 1.0
        m = cv2.GaussianBlur(m, (0, 0), 1.2) * min(1.0, (n - OD + 1) / (PLNE - OD + 1))
        Yd, Ud, Vd = na_yuv(d)
        mu = pul(m)
        Y = Y * (1 - m) + Yd * m
        U = U * (1 - mu) + pul(Ud) * mu
        V = V * (1 - mu) + pul(Vd) * mu
        buf = np.concatenate([np.clip(np.round(p), 0, 255).astype(np.uint8).ravel() for p in (Y, U, V)])
        print(f"snímek {n}: posun {dy:+.2f} px, krytí {m.max():.2f}, nehet {int(nehet.sum())} px")
        if n == 170:
            cv2.imwrite("chat2/deska_170.png", d.astype(np.uint8))
    enc.stdin.write(buf.tobytes())
enc.stdin.close(); enc.wait(); dek.wait()
print("ok", vystup, len(sn), "snímků")
