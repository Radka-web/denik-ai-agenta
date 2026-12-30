"""Vlastní obličej v AI klipu (24. 10. 2026). Spouštět z pracovní složky klipu,
zdroj zdroje/selfie.jpg (ostrá čelní fotka člověka, který s tím souhlasí). PLNE_DO/KONEC patří klipu 035835 (hlava v 1. s skoro stojí).
Model YuNet: cesta v proměnné YUNET_MODEL, výchozí je soubor v aktuální složce (github.com/opencv/opencv_zoo, face_detection_yunet_2023mar.onnx).
Klip 035835: v první sekundě skutečný obličej ze selfie místo obličeje, který nakreslil model.
Selfie se napasuje podobností (oči, nos, koutky úst; detektor YuNet) na obličej v každém snímku, barvy se srovnají
v Lab uvnitř masky (elipsa od obočí po bradu), okraj masky prolnutý. Skládání ve YUV (jen rozdíl pod maskou).
Použití: python -I vlastni_oblicej.py vstup.mp4 vystup.mp4 [--snimek N náhled.png]"""
import os
import sys
import subprocess
import numpy as np
import cv2

MODEL = os.environ.get("YUNET_MODEL", "face_detection_yunet_2023mar.onnx")
SELFIE = cv2.imread("zdroje/selfie.jpg")
PLNE_DO, KONEC = 23, 31                          # plně do konce 1. sekundy, pak prolnutí zpět do snímku 31
FPS = 24


def body(img):
    h, w = img.shape[:2]
    det = cv2.FaceDetectorYN.create(MODEL, "", (w, h), 0.6, 0.3, 5000)
    _, f = det.detect(img)
    if f is None:
        return None
    return f[np.argmax(f[:, 2] * f[:, 3])][4:14].reshape(5, 2).astype(np.float32)


B_SELFIE = body(SELFIE)
OCI = np.linalg.norm(B_SELFIE[1] - B_SELFIE[0])
# maska v souřadnicích selfie: elipsa kolem očí a úst, šířka s rezervou kolem očí, od obočí po bradu
stred_oci, stred_ust = B_SELFIE[:2].mean(0), B_SELFIE[3:].mean(0)
uhel = np.degrees(np.arctan2(*(B_SELFIE[1] - B_SELFIE[0])[::-1]))
stred = stred_oci * 0.55 + stred_ust * 0.45
MASKA_S = np.zeros(SELFIE.shape[:2], np.float32)
cv2.ellipse(MASKA_S, (int(stred[0]), int(stred[1])), (int(OCI * 1.12), int(OCI * 1.0)), uhel, 0, 360, 1.0, -1)
MASKA_S = cv2.GaussianBlur(MASKA_S, (0, 0), OCI * 0.12)


def napasuj(snimek, b):
    """Selfie napasovaná na obličej ve snímku: (obraz BGR float, maska 0..1) v souřadnicích snímku."""
    M, _ = cv2.estimateAffinePartial2D(B_SELFIE, b, method=cv2.LMEDS)
    meritko = np.sqrt(abs(np.linalg.det(M[:, :2])))
    zdroj = cv2.GaussianBlur(SELFIE, (0, 0), max(0.5, 0.45 / meritko))   # proti aliasu při zmenšení ~5x
    h, w = snimek.shape[:2]
    obr = cv2.warpAffine(zdroj, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT).astype(np.float32)
    m = cv2.warpAffine(MASKA_S, M, (w, h), flags=cv2.INTER_LINEAR)
    # barvy v Lab: průměr a rozptyl selfie pod maskou na hodnoty snímku pod maskou
    sel = m > 0.5
    lab_o = cv2.cvtColor(obr.clip(0, 255).astype(np.uint8), cv2.COLOR_BGR2LAB).astype(np.float32)
    lab_s = cv2.cvtColor(snimek, cv2.COLOR_BGR2LAB).astype(np.float32)
    for k in range(3):
        mo, so = lab_o[..., k][sel].mean(), lab_o[..., k][sel].std() + 1e-6
        ms, ss = lab_s[..., k][sel].mean(), lab_s[..., k][sel].std()
        lab_o[..., k] = (lab_o[..., k] - mo) * np.clip(ss / so, 0.7, 1.3) + ms
    obr = cv2.cvtColor(lab_o.clip(0, 255).astype(np.uint8), cv2.COLOR_LAB2BGR).astype(np.float32)
    return obr, m


def na_yuv(bgr):
    b, g, r = bgr[..., 0], bgr[..., 1], bgr[..., 2]
    return (16 + 0.256788 * r + 0.504129 * g + 0.0979059 * b,
            128 - 0.148223 * r - 0.290993 * g + 0.439216 * b,
            128 + 0.439216 * r - 0.367788 * g - 0.0714274 * b)


if __name__ == "__main__":
    vstup, vystup = sys.argv[1], sys.argv[2]
    cap = cv2.VideoCapture(vstup); sn = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        sn.append(f)
    H, W = sn[0].shape[:2]
    # body po snímcích 0..KONEC, vyhlazené klouzavým průměrem přes 5 snímků (proti chvění)
    raw = [body(sn[n]) for n in range(KONEC + 1)]
    chybi = [n for n, b in enumerate(raw) if b is None]
    print("snímky bez nalezeného obličeje:", chybi)
    for n in range(len(raw)):                    # chybějící body = nejbližší soused
        if raw[n] is None:
            raw[n] = next(raw[k] for k in sorted(range(len(raw)), key=lambda k: abs(k - n)) if raw[k] is not None)
    raw = np.array(raw)
    hl = raw.copy()
    for n in range(len(raw)):
        a, b = max(0, n - 2), min(len(raw), n + 3)
        hl[n] = raw[a:b].mean(0)
    print("chvění bodů před/po vyhlazení (px):", round(float(np.abs(np.diff(raw, axis=0)).mean()), 2), round(float(np.abs(np.diff(hl, axis=0)).mean()), 2))
    if "--snimek" in sys.argv:
        n = int(sys.argv[sys.argv.index("--snimek") + 1]); nahled = sys.argv[sys.argv.index("--snimek") + 2]
        obr, m = napasuj(sn[n], hl[n])
        out = (sn[n] * (1 - m[..., None]) + obr * m[..., None]).clip(0, 255).astype(np.uint8)
        cv2.imwrite(nahled, out); cv2.imwrite(nahled.replace(".png", "_maska.png"), (m * 255).astype(np.uint8))
        print("náhled", nahled); sys.exit(0)
    dek = subprocess.Popen(["ffmpeg", "-v", "error", "-i", vstup, "-f", "rawvideo", "-pix_fmt", "yuv420p", "-"], stdout=subprocess.PIPE)
    barvy = ["-color_range", "tv", "-colorspace", "smpte170m", "-color_primaries", "bt709", "-color_trc", "iec61966-2-1"]
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", f"{W}x{H}", "-r", str(FPS),
                            *barvy, "-i", "-", "-i", vstup, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-crf", "15",
                            "-preset", "slow", "-pix_fmt", "yuv420p", *barvy, "-c:a", "copy", "-movflags", "+faststart", vystup],
                           stdin=subprocess.PIPE)
    VEL = W * H * 3 // 2
    for n in range(len(sn)):
        buf = np.frombuffer(dek.stdout.read(VEL), np.uint8)
        if n <= KONEC:
            alfa = 1.0 if n <= PLNE_DO else 1.0 - (n - PLNE_DO) / (KONEC - PLNE_DO + 1)
            obr, m = napasuj(sn[n], hl[n])
            m = m * alfa
            Y = buf[:W * H].reshape(H, W).astype(np.float32)
            U = buf[W * H:W * H * 5 // 4].reshape(H // 2, W // 2).astype(np.float32)
            V = buf[W * H * 5 // 4:].reshape(H // 2, W // 2).astype(np.float32)
            Yd, Ud, Vd = na_yuv(obr)
            pul = lambda a: a.reshape(H // 2, 2, W // 2, 2).mean((1, 3))
            mu = pul(m)
            Y = Y * (1 - m) + Yd * m
            U = U * (1 - mu) + pul(Ud) * mu
            V = V * (1 - mu) + pul(Vd) * mu
            buf = np.concatenate([np.clip(np.round(p), 0, 255).astype(np.uint8).ravel() for p in (Y, U, V)])
        enc.stdin.write(buf.tobytes())
    enc.stdin.close(); enc.wait(); dek.wait()
    print("ok", vystup, len(sn), "snímků")
