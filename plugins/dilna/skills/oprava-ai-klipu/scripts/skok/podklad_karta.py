"""Nový podklad pro klip 6414dad4 (na výšku): referenční snímek 0 s českými texty v komentářové kartě.
Bublina, avatar, odznak a tečky zůstávají; text komentáře je zvolený tak, aby bublinu vyplnil jako originál.
Výstup do podklad/: podklad_novy.png, inkoust_stary.png, inkoust_novy.png, stare_barevne.png, oblasti.json, kontrola_podkladu.png."""
import os
import sys
import json
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

REF, OUTDIR = sys.argv[1], sys.argv[2]
os.makedirs(OUTDIR, exist_ok=True)
FD = "/mnt/c/Windows/Fonts/"
FONT = {"REG": FD + "segoeui.ttf", "SB": FD + "seguisb.ttf", "BD": FD + "segoeuib.ttf"}
S = 4
JMENO, KOMENTAR = "Radomíra Harantová", "Nový kanál Deník AI agenta, mrkněte "
AKCE = [("1 h", (113, 114, 114)), ("To se mi líbí", (100, 100, 100)), ("Odpovědět", (98, 98, 97))]

P0 = cv2.imread(REF).astype(np.float32)
h, w = P0.shape[:2]
P1 = P0.copy()


def font(f, size):
    return ImageFont.truetype(FONT[f], size * S)


def kresli(img, text, f, size, sigma, x, y, fg):
    im = Image.new("L", (w * S, h * S), 0)
    ImageDraw.Draw(im).text((int(round(x * S)), int(round(y * S))), text, font=font(f, size), fill=255, anchor="ls")
    a = cv2.resize(np.asarray(im, np.float32) / 255.0, (w, h), interpolation=cv2.INTER_AREA)
    a = cv2.GaussianBlur(a, (0, 0), sigma) if sigma > 0 else a
    return img * (1 - a[..., None]) + np.array(fg, np.float32) * a[..., None]


def pozadi(x0, y0, x1, y1):
    ram = np.concatenate([P0[y0 - 2:y0, x0:x1].reshape(-1, 3), P0[y1:y1 + 2, x0:x1].reshape(-1, 3)])
    return np.median(ram, axis=0)


# smajlík za textem: vyříznout z reference (barevné pixely v konci řádku)
ex0, ey0, ex1, ey1 = 591, 811, 621, 843   # barevné pixely smajlíku 592-619 x 812-841; odznak začíná na y 843
smajlik = P0[ey0:ey1, ex0:ex1].copy()
print(f"smajlík z reference: x {ex0}-{ex1}, y {ey0}-{ey1}")

oblasti = [
    {"jmeno": "jmeno", "box": [126, 778, 376, 812]},
    {"jmeno": "komentar", "box": [126, 807, 634, 852]},
    {"jmeno": "akce", "box": [126, 856, 494, 889]},
]
# smazat staré texty (pozadí = medián rámečku), v bublině i pod ní
for x0, y0, x1, y1 in ((128, 780, 374, 810), (128, 809, 632, 851)):
    P1[y0:y1, x0:x1] = pozadi(x0, y0, x1, y1)
P1[858:888, 128:492] = pozadi(128, 858, 492, 888)

P1 = kresli(P1, JMENO, "SB", 24.75, 0.6, 131.5, 802.25, (10, 8, 7))
P1 = kresli(P1, KOMENTAR, "REG", 28.0, 0.6, 132.25, 834.25, (6, 5, 4))
x_sm = 132.25 + font("REG", 28.0).getlength(KOMENTAR) / S - 2
P1[ey0:ey1, int(round(x_sm)):int(round(x_sm)) + smajlik.shape[1]] = smajlik
x = 133.25
for t, fg in AKCE:
    P1 = kresli(P1, t, "SB", 24.25, 0.6, x, 879.25, fg)
    x += font("SB", 24.25).getlength(t) / S + 34
print(f"jméno do {131.5 + font('SB', 24.75).getlength(JMENO) / S:.1f}, komentář + smajlík do {x_sm + smajlik.shape[1]:.1f} (bublina končí 640), akce do {x - 34:.1f}")


def lum(img):
    return img[..., 0] * 0.114 + img[..., 1] * 0.587 + img[..., 2] * 0.299


def inkoust(img):
    ink = np.zeros((h, w), np.float32)
    for o in oblasti:
        x0, y0, x1, y1 = o["box"]
        blok = img[y0:y1, x0:x1]
        tma = np.clip((236 - lum(blok)) / 60.0, 0, 1)
        barva = np.clip((np.abs(blok[..., 0] - blok[..., 2]) - 25) / 40.0, 0, 1)
        ink[y0:y1, x0:x1] = np.maximum(ink[y0:y1, x0:x1], np.maximum(tma, barva))
    return ink


barevne = np.zeros((h, w), np.uint8)
barevne[ey0 - 3:ey1 + 3, ex0 - 3:ex1 + 3] = 255   # starý smajlík: maska postavy nesmí brát jeho oranžové pixely
cv2.imwrite(f"{OUTDIR}/stare_barevne.png", barevne)
cv2.imwrite(f"{OUTDIR}/podklad_novy.png", np.clip(P1 + 0.5, 0, 255).astype(np.uint8))
cv2.imwrite(f"{OUTDIR}/inkoust_stary.png", (inkoust(P0) * 255).astype(np.uint8))
cv2.imwrite(f"{OUTDIR}/inkoust_novy.png", (inkoust(P1) * 255).astype(np.uint8))
json.dump(oblasti, open(f"{OUTDIR}/oblasti.json", "w"), indent=1)
v = lambda img: np.clip(img[750:900, :], 0, 255).astype(np.uint8)
cv2.imwrite(f"{OUTDIR}/kontrola_podkladu.png", np.vstack([v(P0), np.zeros((6, w, 3), np.uint8), v(P1)]))
