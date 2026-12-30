"""Nový podklad pro klip d9977c93 (skok z příspěvku): referenční snímek 152 s českým rozhraním.
Lišta: To se mi líbí / Komentovat / 365 (ikony posunuté, podtržení prodloužené). Komentář: jméno, text se
smajlíky vyříznutými z reference, bublina zkrácená na text, odznak 👍 130 a tři tečky posunuté s okrajem,
řádek pod komentářem 11 h / To se mi líbí / Odpovědět. Písmo a souřadnice z fit.json a měření snímku 152.
Výstup do složky podklad/: podklad_novy.png, podklad_prazdny.png, inkoust_stary.png, inkoust_novy.png,
oblasti.json, kontrola_podkladu.png."""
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
JMENO = "Radomíra Harantová"
TEXT1, TEXT2 = "Počkejte, slezu za vámi", "tady nahoře se fakt špatně natáčí"

P0 = cv2.imread(REF).astype(np.float32)
h, w = P0.shape[:2]
P1 = P0.copy()
KARTA = np.array([251.4, 251.4, 251.4], np.float32)
BUBLINA = np.array([236.5, 234.6, 233.2], np.float32)


def font(f, size):
    return ImageFont.truetype(FONT[f], size * S)


def delka(text, f, size):
    return font(f, size).getlength(text) / S


def konec_inkoustu(text, f, size, x):
    l, t, r, b = font(f, size).getbbox(text, anchor="ls")
    return x + r / S


def kresli(img, text, f, size, sigma, x, y, fg):
    im = Image.new("L", (w * S, h * S), 0)
    ImageDraw.Draw(im).text((int(round(x * S)), int(round(y * S))), text, font=font(f, size), fill=255, anchor="ls")
    a = cv2.resize(np.asarray(im, np.float32) / 255.0, (w, h), interpolation=cv2.INTER_AREA)
    a = cv2.GaussianBlur(a, (0, 0), sigma) if sigma > 0 else a
    return img * (1 - a[..., None]) + np.array(fg, np.float32) * a[..., None]


def vloz(img, patch, x, y):
    x, y = int(round(x)), int(round(y))
    img[y:y + patch.shape[0], x:x + patch.shape[1]] = patch
    return img


# ---------- lišta ----------
LY = 111.5  # účaří tlačítek
izo = lambda x0, y0, x1, y1: P0[y0:y1, x0:x1].copy()
ik_koment = izo(191, 86, 231, 122)   # ikona bubliny (inkoust 195-227)
ik_sdilet = izo(411, 86, 450, 122)   # šipka sdílení (415-446)
c365 = izo(455, 86, 503, 122)        # „365“ (460-498), jen posunout
P1[84:124, 78:520] = KARTA
L1 = "To se mi líbí"
konec1 = konec_inkoustu(L1, "SB", 26.0, 87.5)
P1 = kresli(P1, L1, "SB", 26.0, 0.85, 87.5, LY, (159, 100, 39))
x_ik_k = konec1 + (195 - 133) - (195 - 191)   # mezera popisek -> ikona jako u originálu (62 px)
P1 = vloz(P1, ik_koment, x_ik_k, 86)
L2 = "Komentovat"
x_l2 = x_ik_k + (239.5 - 191)
konec2 = konec_inkoustu(L2, "SB", 26.0, x_l2)
P1 = kresli(P1, L2, "SB", 26.0, 0.85, x_l2, LY, (93, 93, 93))
x_ik_s = konec2 + (415 - 358) - (415 - 411)   # 57 px
P1 = vloz(P1, ik_sdilet, x_ik_s, 86)
x_365 = x_ik_s + (455 - 411)
P1 = vloz(P1, c365, x_365, 86)
konec_listy = x_365 + c365.shape[1]
# modré podtržení: profil sloupce ze středu, nový konec = konec popisku + 26 px (jako u originálu)
profil = P0[132:146, 90:130].mean(axis=1)            # 14 řádků x BGR
okraj_l = P0[132:146, 24:34].copy()                  # zakulacený levý konec beze změny
konec_p = int(round(konec1 + 26))
P1[132:146, 22:300] = P0[132:146, 300:301].mean(axis=1)[:, None, :]  # podklad pod podtržením (bez modré)
P1[132:146, 34:konec_p - 9] = profil[:, None, :]
P1[132:146, 24:34] = okraj_l
P1[132:146, konec_p - 9:konec_p + 3] = P0[132:146, 150:162]  # zakulacený pravý konec z originálu (končí na 159)
print(f"lišta: popisek 1 končí {konec1:.1f}, ikona komentáře {x_ik_k:.1f}, popisek 2 {x_l2:.1f}-{konec2:.1f}, "
      f"sdílení {x_ik_s:.1f}, 365 {x_365:.1f}-{konec_listy:.1f}, podtržení do {konec_p}")

# ---------- komentář ----------
modlitba = izo(343, 205, 379, 239)    # 🙏 (346-375)
smich = izo(1071, 205, 1137, 239)     # 🤣😂 (1074-1133)
odznak = izo(1064, 238, 1152, 276)    # 👍 130 (1072-1143)
tecky = izo(1178, 200, 1210, 222)     # ··· (1183-1204)
PRAVY_STARY, R_BUB, BUB_Y0, BUB_Y1, BUB_X0 = 1154, 20, 164, 248, 104
TY, TSIZE, TFG = 229.75, 25.75, (16, 16, 16)
x = 125.5
konec_t1 = konec_inkoustu(TEXT1, "REG", TSIZE, x)
x_mod = x + delka(TEXT1 + " ", "REG", TSIZE) - 2
x_t2 = x_mod + modlitba.shape[1] + delka(" ", "REG", TSIZE) - 3
konec_t2 = konec_inkoustu(TEXT2, "REG", TSIZE, x_t2)
x_smich = x_t2 + delka(TEXT2 + " ", "REG", TSIZE) - 2
konec_textu = x_smich + smich.shape[1] - 3
konec_jmena = konec_inkoustu(JMENO, "SB", 22.75, 124.75)
pravy = int(round(max(konec_textu, konec_jmena) + (PRAVY_STARY - 1133)))
dx = pravy - PRAVY_STARY
# bublinu, odznak a tečky smazat do barvy karty, bublinu nakreslit znovu na novou šířku
P1[BUB_Y0 - 3:BUB_Y1 + 3, BUB_X0 - 2:PRAVY_STARY + 4] = KARTA
P1[238:276, 1064:1152] = KARTA
P1[200:222, 1178:1210] = KARTA
im = Image.new("L", (w * S, h * S), 0)
ImageDraw.Draw(im).rounded_rectangle([BUB_X0 * S, BUB_Y0 * S, pravy * S - 1, BUB_Y1 * S - 1], radius=R_BUB * S, fill=255)
m = cv2.resize(np.asarray(im, np.float32) / 255.0, (w, h), interpolation=cv2.INTER_AREA)[..., None]
P1 = P1 * (1 - m) + BUBLINA * m
# avatar a čára vlákna zůstávají z reference (bublina je nepřekrývá)
P1 = kresli(P1, JMENO, "SB", 22.75, 0.85, 124.75, 199.0, (17, 16, 17))
P1 = kresli(P1, TEXT1, "REG", TSIZE, 0.85, x, TY, TFG)
P1 = vloz(P1, modlitba, x_mod, 205)
P1 = kresli(P1, TEXT2, "REG", TSIZE, 0.85, x_t2, TY, TFG)
P1 = vloz(P1, smich, x_smich, 205)
P1 = vloz(P1, odznak, 1064 + dx, 238)
P1 = vloz(P1, tecky, 1178 + dx, 200)
print(f"komentář: text končí {konec_textu:.1f}, jméno {konec_jmena:.1f}, bublina 104-{pravy} (posun okraje {dx:+d} px)")

# ---------- řádek pod komentářem ----------
P1[253:284, 116:525] = KARTA
x_cas = 122.5
P1 = kresli(P1, "11 h", "REG", 21.75, 0.85, x_cas, 275.0, (82, 82, 82))
x_a1 = konec_inkoustu("11 h", "REG", 21.75, x_cas) + 28
P1 = kresli(P1, "To se mi líbí", "BD", 22.25, 0.85, x_a1, 275.0, (121, 121, 121))
x_a2 = konec_inkoustu("To se mi líbí", "BD", 22.25, x_a1) + 30
P1 = kresli(P1, "Odpovědět", "BD", 22.25, 0.85, x_a2, 275.0, (121, 121, 121))

# ---------- oblasti, inkoust ----------
oblasti = [
    {"jmeno": "lista", "box": [78, 84, int(max(520, konec_listy)) + 6, 124]},
    {"jmeno": "podtrzeni", "box": [22, 132, 302, 146]},
    {"jmeno": "komentar", "box": [100, 160, 1215, 278]},
    {"jmeno": "akce", "box": [114, 250, 528, 285]},
]


def lum(img):
    return img[..., 0] * 0.114 + img[..., 1] * 0.587 + img[..., 2] * 0.299


def inkoust(img):
    ink = np.zeros((h, w), np.float32)
    for o in oblasti:
        x0, y0, x1, y1 = o["box"]
        blok = img[y0:y1, x0:x1]
        tma = np.clip((236 - lum(blok)) / 60.0, 0, 1)                      # písmo, ikony
        barva = np.clip((np.abs(blok[..., 0] - blok[..., 2]) - 25) / 40.0, 0, 1)  # modrá, smajlíky
        ink[y0:y1, x0:x1] = np.maximum(ink[y0:y1, x0:x1], np.maximum(tma, barva))
    return ink


# staré smajlíky a odznak: tam maska postavy nesmí brát oranžové a žluté pixely (zbytky starých smajlíků mezi vlasy)
barevne = np.zeros((h, w), np.uint8)
for x0, y0, x1, y1 in ((343, 205, 379, 239), (1071, 205, 1137, 239), (1064, 238, 1152, 276)):
    barevne[y0 - 3:y1 + 3, x0 - 3:x1 + 3] = 255
cv2.imwrite(f"{OUTDIR}/stare_barevne.png", barevne)
cv2.imwrite(f"{OUTDIR}/podklad_novy.png", np.clip(P1 + 0.5, 0, 255).astype(np.uint8))
cv2.imwrite(f"{OUTDIR}/podklad_prazdny.png", np.clip(P1 + 0.5, 0, 255).astype(np.uint8))
cv2.imwrite(f"{OUTDIR}/inkoust_stary.png", (inkoust(P0) * 255).astype(np.uint8))
cv2.imwrite(f"{OUTDIR}/inkoust_novy.png", (inkoust(P1) * 255).astype(np.uint8))
json.dump(oblasti, open(f"{OUTDIR}/oblasti.json", "w"), indent=1)
v = lambda img: np.clip(img[76:290, 0:1280], 0, 255).astype(np.uint8)
cv2.imwrite(f"{OUTDIR}/kontrola_podkladu.png", np.vstack([v(P0), np.zeros((6, 1280, 3), np.uint8), v(P1)]))
