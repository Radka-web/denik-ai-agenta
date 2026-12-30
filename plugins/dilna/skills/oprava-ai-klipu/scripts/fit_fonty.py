"""Napodobení písma: pro každý textový prvek najde řez, velikost, polohu účaří a rozostření Segoe UI,
které nejlépe sedí na snímek 0. Výstup: fit.json + kontrolní obrázek (originál / napodobenina)."""
import sys
import json
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

F0, OUT_JSON, OUT_PNG = sys.argv[1], sys.argv[2], sys.argv[3]
FD = "/mnt/c/Windows/Fonts/"
REG, SB, BD = FD + "segoeui.ttf", FD + "seguisb.ttf", FD + "segoeuib.ttf"
S = 4  # nadvzorkování

# prvek: (výřez x0,y0,x1,y1 ve snímku 0, starý text, kandidátní řezy)
PRVKY = {
    "jmeno": ((410, 24, 590, 54), "Radomira Harantová", [SB, BD]),
    "datum": ((410, 52, 516, 76), "13. října v 13:18", [REG, SB]),
    "text1": ((356, 83, 895, 112), "Radomira Harantová patire bévažiní sěn takú přeča, vežinině pooknytá", [REG, SB]),
    "text1a": ((356, 83, 512, 112), "Radomira Harantová", [REG, SB]),
    "text2": ((356, 105, 690, 134), "buřeve prolknutá. #facelmetsi... #Facebook", [REG, SB]),
    "text2a": ((356, 105, 495, 134), "buřeve prolknutá.", [REG, SB]),
    "text2b": ((493, 105, 690, 134), "#facelmetsi... #Facebook", [REG, SB]),
    "pocty": ((727, 484, 913, 510), "13 Komneháki  273 K staes", [REG]),
    "tlac1": ((420, 523, 501, 553), "Opkinične", [SB, BD, REG]),
    "tlac2": ((587, 523, 667, 553), "Kommenti", [SB, BD, REG]),
    "tlac3": ((747, 523, 833, 553), "Komzzzlnjé", [SB, BD, REG]),
    "razeni": ((797, 560, 891, 586), "Mosndetzánt", [SB, BD, REG]),
    "koment": ((404, 612, 829, 642), "Po nadry a přakodnocu je ralě nčeřviní, v posse kané vertahí divici", [REG, SB]),
    "komenta": ((404, 612, 562, 642), "Po nadry a přakodnocu", [REG, SB]),
    "akce": ((406, 640, 571, 664), "Lilke · Retute · Replly · 3oh", [SB, BD]),
    "pole": ((406, 673, 547, 701), "Write a kommentý...", [REG]),
}


def render4(text, font, size):
    """Inkoust textu ve 4x rozlišení; vrací (pole 0..1, x_počátku, y_účaří) v pixelech 4x."""
    f = ImageFont.truetype(font, size * S)
    l, t, r, b = f.getbbox(text, anchor="ls")
    pad = 1 * S
    W, H = r - l + 2 * pad, b - t + 2 * pad
    im = Image.new("L", (W, H), 0)
    ox, oy = pad - l, pad - t
    ImageDraw.Draw(im).text((ox, oy), text, font=f, fill=255, anchor="ls")
    return np.asarray(im, np.float32) / 255.0, ox, oy


def lum(img):
    return img[..., 0] * 0.114 + img[..., 1] * 0.587 + img[..., 2] * 0.299


f0 = cv2.imread(F0).astype(np.float32)
vysledky = {}
nahledy = []
for name, (box, text, fonty) in PRVKY.items():
    x0, y0, x1, y1 = box
    O = f0[y0:y1, x0:x1]
    L = lum(O)
    bg = float(np.percentile(L, 90))
    ink_obs = np.clip(bg - L, 0, None)
    ys, xs = np.where(ink_obs > 30)
    obs4 = cv2.resize(ink_obs, None, fx=S, fy=S, interpolation=cv2.INTER_CUBIC)
    best = None
    for font in fonty:
        for size in np.arange(11.0, 20.01, 0.25):
            ink4, ox, oy = render4(text, font, float(size))
            if ink4.shape[0] >= obs4.shape[0] or ink4.shape[1] >= obs4.shape[1]:
                continue
            for sig in (0.0, 0.35, 0.6, 0.85):
                t4 = cv2.GaussianBlur(ink4, (0, 0), sig * S) if sig > 0 else ink4
                r = cv2.matchTemplate(obs4, t4, cv2.TM_CCOEFF_NORMED)
                _, mx, _, loc = cv2.minMaxLoc(r)
                if best is None or mx > best[0]:
                    best = (mx, font, float(size), sig, loc, ox, oy)
    corr, font, size, sig, loc, ox, oy = best
    # počátek (levý okraj, účaří) v souřadnicích snímku 0, přesnost 0,25 px
    X = x0 + (loc[0] + ox) / S
    Y = y0 + (loc[1] + oy) / S
    # barva: O = a + b*ink po kanálech, ink vykreslený na přesnou pozici
    ink4, ox4, oy4 = render4(text, font, size)
    canvas = np.zeros((O.shape[0] * S, O.shape[1] * S), np.float32)
    px, py = loc
    hh, ww = ink4.shape
    canvas[py:py + hh, px:px + ww] = np.maximum(canvas[py:py + hh, px:px + ww], ink4[: canvas.shape[0] - py, : canvas.shape[1] - px])
    ink1 = cv2.resize(canvas, (O.shape[1], O.shape[0]), interpolation=cv2.INTER_AREA)
    if sig > 0:
        ink1 = cv2.GaussianBlur(ink1, (0, 0), sig)
    A = np.stack([np.ones(ink1.size), ink1.reshape(-1)], 1)
    barvy = []
    for c in range(3):
        a, b = np.linalg.lstsq(A, O[..., c].reshape(-1), rcond=None)[0]
        barvy.append((a, b))
    pozadi = [float(a) for a, b in barvy]
    pismo = [float(a + b) for a, b in barvy]
    synt = np.stack([a + b * ink1 for a, b in barvy], 2)
    err = float(np.mean(np.abs(synt - O)))
    vysledky[name] = {"font": font, "size": size, "sigma": sig, "x": X, "y": Y, "corr": corr, "err": err,
                      "bg_bgr": pozadi, "fg_bgr": pismo, "box": box, "ink_bbox": [int(xs.min()) + x0, int(ys.min()) + y0, int(xs.max()) + x0, int(ys.max()) + y0]}
    print(f"{name:7s} {font.split('/')[-1]:12s} size={size:5.2f} sigma={sig:.2f} x={X:7.2f} y={Y:7.2f} corr={corr:.3f} "
          f"err={err:5.2f} bg={np.round(pozadi).astype(int)} fg={np.round(pismo).astype(int)} ink={vysledky[name]['ink_bbox']}")
    pair = np.vstack([O, synt, np.full((2, O.shape[1], 3), 255.0)])
    nahledy.append(cv2.resize(np.clip(pair, 0, 255).astype(np.uint8), None, fx=2, fy=2, interpolation=cv2.INTER_NEAREST))

json.dump(vysledky, open(OUT_JSON, "w"), ensure_ascii=False, indent=1)
Wmax = max(n.shape[1] for n in nahledy)
sheet = np.vstack([np.pad(n, ((0, 0), (0, Wmax - n.shape[1]), (0, 0)), constant_values=255) for n in nahledy])
cv2.imwrite(OUT_PNG, sheet)
