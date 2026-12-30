"""Opravený podklad P0': snímek 0 se smazanými nesmyslnými texty a vykreslenými novými (Segoe UI dle fit.json).
Vstup: snímek 0, texty.json. Výstup: podklad_novy.png, oblasti.json (oblasti k nahrazení v souřadnicích snímku 0),
inkoust_stary.png / inkoust_novy.png (maska písma pro odhad stínu), kontrola_podkladu.png."""
import sys
import json
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

F0, TEXTY, OUTDIR = sys.argv[1], sys.argv[2], sys.argv[3]
FD = "/mnt/c/Windows/Fonts/"
FONT = {"REG": FD + "segoeui.ttf", "SB": FD + "seguisb.ttf", "BD": FD + "segoeuib.ttf"}
S = 4

P0 = cv2.imread(F0).astype(np.float32)
h, w = P0.shape[:2]
P1 = P0.copy()
P1bg = P0.copy()  # jen smazané staré texty, bez nových (pro režim 'vymazat')
ink_novy = np.zeros((h, w), np.float32)


def lum(img):
    return img[..., 0] * 0.114 + img[..., 1] * 0.587 + img[..., 2] * 0.299


def ink_text(text, font, size, sigma, x, y):
    """Inkoust textu (0..1) v plném snímku, počátek (x = levý okraj počátku, y = účaří) s přesností 1/4 px."""
    f = ImageFont.truetype(FONT[font], size * S)
    X, Y = int(round(x * S)), int(round(y * S))
    im = Image.new("L", (w * S, h * S), 0)
    ImageDraw.Draw(im).text((X, Y), text, font=f, fill=255, anchor="ls")
    a = cv2.resize(np.asarray(im, np.float32) / 255.0, (w, h), interpolation=cv2.INTER_AREA)
    return cv2.GaussianBlur(a, (0, 0), sigma) if sigma > 0 else a


def sirka(text, font, size):
    f = ImageFont.truetype(FONT[font], size * S)
    l, t, r, b = f.getbbox(text, anchor="ls")
    return l / S, r / S


cfg = json.load(open(TEXTY))
oblasti = []
for el in cfg["prvky"]:
    x0, y0, x1, y1 = el["smazat"]
    blok = P0[y0:y1, x0:x1]
    # pozadí = medián světlých pixelů v okolí rámečku
    ram = np.concatenate([P0[y0 - 2:y0, x0:x1].reshape(-1, 3), P0[y1:y1 + 2, x0:x1].reshape(-1, 3),
                          P0[y0:y1, x0 - 2:x0].reshape(-1, 3), P0[y0:y1, x1:x1 + 2].reshape(-1, 3)])
    bg = np.median(ram, axis=0)
    P1[y0:y1, x0:x1] = bg
    P1bg[y0:y1, x0:x1] = bg
    nbox = [x0, y0, x1, y1]
    # zachovávané kousky (smajlíky za komentářem): vystřihnout ze snímku 0 a smazat staré místo
    presuny = []
    for pr in el.get("presun", []):
        px0, py0, px1, py1 = pr["z"]
        presuny.append((pr, P0[py0:py1, px0:px1].copy()))
        P1[py0:py1, px0:px1] = bg
        nbox = [min(nbox[0], px0), min(nbox[1], py0), max(nbox[2], px1), max(nbox[3], py1)]
    konec_textu = None
    for radek in el["radky"]:
        segs = radek["segmenty"]
        if "x_vpravo" in radek:  # zarovnání pravého okraje písma
            celkem = "".join(s["text"] for s in segs)
            l, r = sirka(celkem, segs[0]["font"], segs[0]["size"])
            x = radek["x_vpravo"] - r
        else:
            x = radek["x"]
        for s in segs:
            if "emoji_z" in s:
                # smajlík vyříznutý ze snímku 0 (průhlednost vůči známé barvě pozadí), zvětšený na velikost písma
                ex0, ey0, ex1, ey1 = s["emoji_z"]
                zdroj = cv2.imread(s["emoji_zdroj"]).astype(np.float32) if "emoji_zdroj" in s else P0
                Cp = zdroj[ey0:ey1, ex0:ex1]
                pb = np.array(s["pozadi_z"], np.float32)
                al = np.clip(np.abs(Cp - pb).max(axis=2) / 40.0, 0, 1)
                plny = cv2.morphologyEx((al > 0.5).astype(np.uint8), cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
                cnt, _ = cv2.findContours(plny, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
                vypln = np.zeros_like(plny)
                cv2.drawContours(vypln, cnt, -1, 1, -1)
                al = np.maximum(al, cv2.erode(vypln, np.ones((3, 3), np.uint8)).astype(np.float32))
                F = pb + (Cp - pb) / np.maximum(al, 0.05)[..., None]
                k = s["meritko"]
                nw, nh = int(round((ex1 - ex0) * k)), int(round((ey1 - ey0) * k))
                Fa = cv2.resize(F * al[..., None], (nw, nh), interpolation=cv2.INTER_CUBIC)
                aa = np.clip(cv2.resize(al, (nw, nh), interpolation=cv2.INTER_CUBIC), 0, 1)
                Fs = Fa / np.maximum(aa, 1e-3)[..., None]
                ex, ey = int(round(x + s.get("mezera", 0))), int(round(radek["y"] + s["dy_horni"] * k))
                P1[ey:ey + nh, ex:ex + nw] = P1[ey:ey + nh, ex:ex + nw] * (1 - aa[..., None]) + np.clip(Fs, 0, 255) * aa[..., None]
                ink_novy[ey:ey + nh, ex:ex + nw] = np.maximum(ink_novy[ey:ey + nh, ex:ex + nw], aa)
                nbox = [min(nbox[0], ex), min(nbox[1], ey), max(nbox[2], ex + nw), max(nbox[3], ey + nh)]
                konec_textu = ex + nw
                x = ex + nw
                continue
            a = ink_text(s["text"], s["font"], s["size"], s["sigma"], x, radek["y"])
            fg = np.array(s["fg"], np.float32)
            P1 = P1 * (1 - a[..., None]) + fg * a[..., None]
            ink_novy = np.maximum(ink_novy, a)
            ys, xs = np.where(a > 0.02)
            if len(xs):
                nbox = [min(nbox[0], xs.min()), min(nbox[1], ys.min()), max(nbox[2], xs.max() + 1), max(nbox[3], ys.max() + 1)]
            l, r = sirka(s["text"], s["font"], s["size"])
            konec_textu = x + r
            x += ImageFont.truetype(FONT[s["font"]], s["size"] * S).getlength(s["text"]) / S
    konec_obsahu = konec_textu
    for pr, patch in presuny:
        px0, py0, px1, py1 = pr["z"]
        nx = int(round(konec_textu + pr["mezera"]))
        P1[py0:py1, nx:nx + (px1 - px0)] = patch
        konec_obsahu = nx + (px1 - px0)
        nbox = [min(nbox[0], nx), min(nbox[1], py0), max(nbox[2], nx + px1 - px0), max(nbox[3], py1)]
    if "bublina" in el:
        # bublina komentáře obepíná text: překreslit na novou délku, jméno a odznak reakce přenést
        bu = el["bublina"]
        bx0, by0, bx1, by1 = bu["box"]
        vrstva = P1.copy()  # obsah bubliny (nový text, smajlíky) vykreslený výše
        jx0, jy0, jx1, jy1 = bu["jmeno"]
        prava = int(round(max(jx1, konec_obsahu) + bu["okraj_vpravo"]))
        ox0, oy0, ox1, oy1 = bu["odznak"]
        odznak = P0[oy0:oy1, ox0:ox1].copy()
        karta = np.array(bu["karta"], np.float32)
        P1[by0 - 4:by1 + 2, bx0 - 6:bx1 + 8] = karta
        P1[oy0:oy1, ox0:ox1] = karta
        dno = by1 - bu.get("posun_dolu", 0)  # bublina se zkrátí i na výšku, když ubyde řádek
        im = Image.new("L", (w * S, h * S), 0)
        ImageDraw.Draw(im).rounded_rectangle([bx0 * S, by0 * S, prava * S - 1, dno * S - 1], radius=bu["r"] * S, fill=255)
        m = cv2.resize(np.asarray(im, np.float32) / 255.0, (w, h), interpolation=cv2.INTER_AREA)[..., None]
        P1 = P1 * (1 - m) + np.array(bu["barva"], np.float32) * m
        # jméno a text ze vrstvy dovnitř nové bubliny (stejná barva podkladu)
        P1[jy0:jy1, jx0:jx1] = P0[jy0:jy1, jx0:jx1]
        tx0, ty0, tx1, ty1 = el["smazat"]
        vnitrek = np.zeros((h, w), bool)
        vnitrek[ty0:min(ty1, dno - 3), tx0:min(prava - 4, w)] = True
        P1[vnitrek] = vrstva[vnitrek]
        dx = prava - bx1
        dy = dno - by1
        P1[oy0 + dy:oy1 + dy, ox0 + dx:ox1 + dx] = odznak
        nbox = [min(nbox[0], bx0 - 6), min(nbox[1], by0 - 4), max(nbox[2], bx1 + 8, ox1), max(nbox[3], oy1)]
        print(f"   bublina: pravý okraj {bx1} -> {prava}, odznak posunut o {dx} px")
    oblasti.append({"jmeno": el["jmeno"], "box": [int(v) for v in nbox], "pozadi": bg.tolist(), "rezim": el.get("rezim", "maska")})
    print(f"{el['jmeno']:8s} smazat={el['smazat']} oblast={[int(v) for v in nbox]} pozadí={np.round(bg).astype(int)}")

# maska starého písma: tmavší než pozadí v oblastech
ink_stary = np.zeros((h, w), np.float32)
for o in oblasti:
    x0, y0, x1, y1 = o["box"]
    bl = lum(np.array(o["pozadi"], np.float32)[None, None, :])[0, 0]
    ink_stary[y0:y1, x0:x1] = np.clip((bl - lum(P0[y0:y1, x0:x1])) / 60.0, 0, 1)

cv2.imwrite(f"{OUTDIR}/podklad_novy.png", np.clip(P1 + 0.5, 0, 255).astype(np.uint8))
cv2.imwrite(f"{OUTDIR}/podklad_prazdny.png", np.clip(P1bg + 0.5, 0, 255).astype(np.uint8))
cv2.imwrite(f"{OUTDIR}/inkoust_stary.png", (ink_stary * 255).astype(np.uint8))
cv2.imwrite(f"{OUTDIR}/inkoust_novy.png", (ink_novy * 255).astype(np.uint8))
json.dump(oblasti, open(f"{OUTDIR}/oblasti.json", "w"), ensure_ascii=False, indent=1)

# kontrola: karta před a po, výřezy hlavičky a spodku, 2x
def vyrez(img, y0, y1):
    return cv2.resize(np.clip(img[y0:y1, 340:940], 0, 255).astype(np.uint8), None, fx=2, fy=2, interpolation=cv2.INTER_NEAREST)
sheet = np.vstack([vyrez(P0, 20, 135), vyrez(P1, 20, 135), np.full((6, 1200, 3), 0, np.uint8),
                   vyrez(P0, 480, 705), vyrez(P1, 480, 705)])
cv2.imwrite(f"{OUTDIR}/kontrola_podkladu.png", sheet)
