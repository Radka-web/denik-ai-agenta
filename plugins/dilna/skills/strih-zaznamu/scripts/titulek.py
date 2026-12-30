#!/usr/bin/env python3
"""Titulky jako průhledné PNG přes celý snímek (vrstvy pro render.py, pole "titulky").

Styly:
  stred     řádky na střed v úrovni očí (úvodní titulek, mince); měkký stín
  jmenovka  jméno + role v dolní třetině (ne u okraje), jemný tmavý pruh pod textem a tenká linka
  zaver     logo (PNG/SVG) nad řádky textu na střed, pro závěrečnou kartu
První řádek = hlavní (barva --barva), další řádky menší (--velikost2, barva --barva2).

Použití:
  titulek.py out.png --radek "Jana Vzorová" --radek "zpěv" --styl jmenovka --pismo Montserrat-VF.ttf
  titulek.py out.png --radek "Hudební večer" --radek "1. ledna 2030" --styl zaver --logo logo.svg
Volby: --w --h --pismo --vaha (Medium) --vaha2 (Light) --velikost --velikost2 (podíl) --barva --barva2
       --y (střed bloku, podíl výšky; výchozí stred 0.45, jmenovka 0.76, zaver 0.5) --x (jmenovka: levý okraj, podíl)
"""
import argparse
import io

from PIL import Image, ImageDraw, ImageFilter, ImageFont

VYCHOZI_PISMO = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def pismo(cesta, velikost, vaha):
    f = ImageFont.truetype(cesta, velikost)
    if vaha:
        try:
            f.set_variation_by_name(vaha)
        except Exception:  # noqa: BLE001  (nevariabilní písmo)
            pass
    return f


def nacti_logo(cesta, vyska):
    if cesta.lower().endswith(".svg"):
        import cairosvg
        png = cairosvg.svg2png(url=cesta, output_height=vyska)
        return Image.open(io.BytesIO(png)).convert("RGBA")
    im = Image.open(cesta).convert("RGBA")
    return im.resize((int(im.width * vyska / im.height), vyska), Image.LANCZOS)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("vystup")
    ap.add_argument("--radek", action="append", default=[])
    ap.add_argument("--styl", choices=["stred", "jmenovka", "zaver"], default="stred")
    ap.add_argument("--w", type=int, default=1920)
    ap.add_argument("--h", type=int, default=1080)
    ap.add_argument("--pismo", default=VYCHOZI_PISMO)
    ap.add_argument("--vaha", default="Medium")
    ap.add_argument("--vaha2", default="Light")
    ap.add_argument("--velikost", type=int)
    ap.add_argument("--velikost2", type=float, default=0.6)
    ap.add_argument("--barva", default="#FFFFFF")
    ap.add_argument("--barva2", default="#E2E0D8")
    ap.add_argument("--y", type=float)
    ap.add_argument("--x", type=float, default=0.07)
    ap.add_argument("--logo")
    ap.add_argument("--bez-podkladu", action="store_true", help="styl stred/zaver bez tmavého pozadí pod textem")
    ap.add_argument("--logo-vyska", type=float, default=0.16, help="výška loga jako podíl výšky snímku")
    a = ap.parse_args()

    zaklad = min(a.w, a.h)
    vel = a.velikost or int(zaklad * {"stred": 0.085, "jmenovka": 0.052, "zaver": 0.06}[a.styl])
    y_stred = a.y if a.y is not None else {"stred": 0.45, "jmenovka": 0.76, "zaver": 0.52}[a.styl]
    platno = Image.new("RGBA", (a.w, a.h), (0, 0, 0, 0))
    radky = []
    for i, text in enumerate(a.radek):
        v = vel if i == 0 else int(vel * a.velikost2)
        f = pismo(a.pismo, v, a.vaha if i == 0 else a.vaha2)
        radky.append((text, f, f.getbbox(text), a.barva if i == 0 else a.barva2, v))
    mezera = int(vel * 0.32)
    vyska_textu = sum(b[3] - b[1] for _, _, b, _, _ in radky) + mezera * max(0, len(radky) - 1)
    logo = nacti_logo(a.logo, int(a.h * a.logo_vyska)) if a.logo and a.styl == "zaver" else None
    vyska_bloku = vyska_textu + ((logo.height + int(vel * 0.9)) if logo else 0)
    y = int(a.h * y_stred - vyska_bloku / 2)

    if a.styl == "jmenovka":
        sirka_textu = max(b[2] - b[0] for _, _, b, _, _ in radky) if radky else 0
        x0 = int(a.w * a.x)
        # jemný tmavý pruh pod textem, do stran mizí
        pruh = Image.new("RGBA", (a.w, a.h), (0, 0, 0, 0))
        dp = ImageDraw.Draw(pruh)
        okraj = int(vel * 0.55)
        dp.rectangle([x0 - okraj, y - okraj, x0 + sirka_textu + okraj * 3, y + vyska_textu + okraj], fill=(0, 20, 40, 175))
        pruh = pruh.filter(ImageFilter.GaussianBlur(okraj * 0.8))
        platno = Image.alpha_composite(platno, pruh)
        d = ImageDraw.Draw(platno)
        d.rectangle([x0 - int(vel * 0.32), y + int(vel * 0.05), x0 - int(vel * 0.32) + max(2, vel // 16),
                     y + vyska_textu - int(vel * 0.05)], fill=a.barva2)
        for text, f, box, barva, v in radky:
            d.text((x0 - box[0], y - box[1]), text, font=f, fill=barva)
            y += (box[3] - box[1]) + mezera
        platno.save(a.vystup)
        print(a.vystup)
        return

    if not a.bez_podkladu:  # měkké tmavé pozadí pod textem, ať je čitelný i na pestrém záběru
        sirka = max([b[2] - b[0] for _, _, b, _, _ in radky] + [logo.width if logo else 0])
        okraj = int(vel * 0.9)
        podklad = Image.new("RGBA", (a.w, a.h), (0, 0, 0, 0))
        ImageDraw.Draw(podklad).rounded_rectangle(
            [(a.w - sirka) // 2 - okraj, y - okraj, (a.w + sirka) // 2 + okraj, y + vyska_bloku + okraj],
            radius=okraj, fill=(0, 15, 30, 150))
        platno = Image.alpha_composite(platno, podklad.filter(ImageFilter.GaussianBlur(okraj * 0.6)))
    stin = Image.new("RGBA", (a.w, a.h), (0, 0, 0, 0))
    ds, dt = ImageDraw.Draw(stin), ImageDraw.Draw(platno)
    if logo:
        platno.alpha_composite(logo, ((a.w - logo.width) // 2, y))
        y += logo.height + int(vel * 0.9)
    for text, f, box, barva, v in radky:
        x = (a.w - (box[2] - box[0])) // 2 - box[0]
        ds.text((x, y - box[1] + max(2, v // 30)), text, font=f, fill=(0, 0, 0, 170))
        dt.text((x, y - box[1]), text, font=f, fill=barva)
        y += (box[3] - box[1]) + mezera
    stin = stin.filter(ImageFilter.GaussianBlur(max(3, vel // 14)))
    Image.alpha_composite(stin, platno).save(a.vystup)
    print(a.vystup)


if __name__ == "__main__":
    main()
