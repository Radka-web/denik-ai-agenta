"""Autorka z výsledku generovala v chatu s Argonem (24. 10. 2026).
Hlavička a lišta = pixely ze screenshotu vlastního příspěvku na FB, čísla Segoe UI 15,5 px.
První snímek pro Omni: dva příspěvky FB pod sebou, 720x1280 (9:16).
Nahoře příspěvek s fotkou autorky v křesle, dole její příspěvek (hlavička a lišta přímo ze screenshotu)
s fotkou prázdného studia. Skládá se v měřítku screenshotu (šířka 736) a nakonec se zmenší na 720x1280.
Použití: python -I slozit_prvni_snimek.py studio.png vystup.png [horni_foto.png]
(poslední snímek: horni_foto = prázdné křeslo, studio s postavou se pak vloží ze snímku Omni)"""
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H = 736, 1309
STRANKA = (240, 242, 245)
SEDA_TEXT = (101, 103, 107)                      # změřeno na číslicích lišty (101, 104, 108)
FONT = "/mnt/c/Windows/Fonts/segoeui.ttf"
VELIKOST = 15.5                                  # fit na číslici „5“ v liště (výška 11, šířka 7 px)

fb = Image.open("vstup/fb.png").convert("RGB")
foto = Image.open(sys.argv[3] if len(sys.argv) > 3 else "vstup/foto_r1c1.jpg").convert("RGB")
studio = Image.open(sys.argv[1]).convert("RGB")


def vypln(img, sirka, vyska, stred_y=0.5):
    """Ořez na poměr sirka:vyska (svisle podle stred_y) a zmenšení."""
    w, h = img.size
    if w / h > sirka / vyska:
        nw = round(h * sirka / vyska); x0 = (w - nw) // 2
        img = img.crop((x0, 0, x0 + nw, h))
    else:
        nh = round(w * vyska / sirka); y0 = round((h - nh) * stred_y)
        img = img.crop((0, y0, w, y0 + nh))
    return img.resize((sirka, vyska), Image.LANCZOS)


def text(platno, x, baseline, retezec):
    """Segoe UI ve 4x nadvzorkování, levý okraj x, účaří baseline; vrací pravý okraj."""
    f = ImageFont.truetype(FONT, round(VELIKOST * 4))
    sirka = f.getlength(retezec) / 4
    w = int(sirka) + 8
    velka = Image.new("L", (w * 4, 120), 0)
    ImageDraw.Draw(velka).text((8, 88), retezec, font=f, fill=255, anchor="ls")   # 1x: levý okraj 2, účaří 22
    maska = velka.resize((w, 30), Image.LANCZOS)
    platno.paste(Image.new("RGB", maska.size, SEDA_TEXT), (round(x - 2), round(baseline - 22)), maska)
    return x + sirka


platno = Image.new("RGB", (W, H), STRANKA)
y = 0

# horní (cizí) příspěvek: bílý pruh, fotka 4:3, lišta s čísly
Image.Image.paste(platno, (255, 255, 255), (0, 0, W, 20)); y = 20
platno.paste(vypln(foto, W, 552, stred_y=0.75), (0, y)); y += 552
lista = fb.crop((0, 598, W, 655)).copy()
ImageDraw.Draw(lista).rectangle((10, 6, 300, 48), fill=(255, 255, 255))   # pryč ikony a čísla 5 / 3
ikony = {k: fb.crop((x0 - 1, 609, x1 + 2, 638)) for k, (x0, x1) in
         {"palec": (22, 46), "bublina": (96, 120), "sipka": (170, 193)}.items()}
BASE = 630 - 598                                  # účaří číslic (spodek „5“ = řádek 629)
x = 22
for ikona, cislo in (("palec", "22 tis."), ("bublina", "252"), ("sipka", "104")):
    lista.paste(ikony[ikona], (x - 1, 609 - 598))
    konec = text(lista, x + 36, BASE, cislo)
    x = round(konec) + 32
platno.paste(lista, (0, y)); y += lista.size[1]
y += 12                                            # mezera mezi kartami

# příspěvek autorky: hlavička ze screenshotu, fotka studia 16:9, Zobrazit přehledy + lišta
platno.paste(fb.crop((0, 0, W, 70)), (0, y)); y += 70
platno.paste(vypln(studio, W, 414), (0, y)); y += 414
platno.paste(fb.crop((0, 563, W, 727)), (0, y)); y += 164
Image.Image.paste(platno, (255, 255, 255), (0, y, W, H))
assert y <= H, y

vysledek = platno.resize((720, 1280), Image.LANCZOS)
vysledek.save(sys.argv[2])
vysledek.save(sys.argv[2].rsplit(".", 1)[0] + ".jpg", quality=95)
print("ok", sys.argv[2], "volný spodek", H - y, "px")

# kontrola fitu písma: vykreslená „5“ musí sedět na původní (x 58–64, y 619–629)
zkouska = Image.new("RGB", (80, 60), (255, 255, 255))
text(zkouska, 58 - 40, 630 - 600, "5")
d = np.asarray(zkouska).sum(2) < 600
ys, xs = np.where(d)
print("fit „5“: x", xs.min() + 40, xs.max() + 40, "y", ys.min() + 600, ys.max() + 600, "(cíl x 58–64, y 619–629)")
