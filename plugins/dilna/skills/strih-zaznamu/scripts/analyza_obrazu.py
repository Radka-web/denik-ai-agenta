#!/usr/bin/env python3
"""Technická analýza záběrů z proxy: ostrost, jas, přepal, tma, pohyb, švenk, třes po sekundách.
A kontaktní archy (náhledy s časem v souboru i v referenci a s vlajkami kvality).

Výstupy: dilna/analyza/obraz_<id>.json, dilna/nahledy/<id>_NN.jpg
Vlajky na sekundu: neostre, tma, prepal, tres, svenk (relativně k dané kameře, ne absolutně).
V náhledech zkratkou: N neostré, T tma, P přepal, R třes, S švenk (třes a švenk u ruční kamery bývá záměr).

Použití: analyza_obrazu.py <dilna> [--krok-nahledu 10] [--jen ID ...]
"""
import argparse
import json
import math
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

VZORKU_ZA_S = 4


def cas(t: float) -> str:
    if t is None:
        return "-"
    znak = "-" if t < 0 else ""
    m, s = divmod(abs(t), 60)
    return f"{znak}{int(m)}:{s:04.1f}"


def analyzuj(proxy: Path):
    cap = cv2.VideoCapture(str(proxy))
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    krok = max(1, round(fps / VZORKU_ZA_S))
    vzorky, predchozi, i = [], None, 0
    while True:
        ok = cap.grab()
        if not ok:
            break
        if i % krok == 0:
            ok, snimek = cap.retrieve()
            if not ok:
                break
            sedy = cv2.cvtColor(cv2.resize(snimek, (320, 180), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
            ostrost = float(cv2.Laplacian(sedy, cv2.CV_64F).var())
            jas = float(sedy.mean())
            prepal = float((sedy > 245).mean() * 100)
            tma = float((sedy < 10).mean() * 100)
            pohyb, dx, dy = 0.0, 0.0, 0.0
            f32 = np.float32(cv2.GaussianBlur(sedy, (5, 5), 0))
            if predchozi is not None:
                pohyb = float(np.abs(f32 - predchozi).mean())
                (dx, dy), _ = cv2.phaseCorrelate(predchozi, f32)
            predchozi = f32
            vzorky.append((i / fps, ostrost, jas, prepal, tma, pohyb, dx, dy))
        i += 1
    cap.release()
    return vzorky, i / fps


def po_sekundach(vzorky, delka: float):
    if not vzorky:
        return []
    a = np.array(vzorky)
    ostrost_ref = np.percentile(a[:, 1], 90) or 1.0
    pohyb_ref = np.percentile(a[:, 5], 50) + 1e-6
    sekundy = []
    for s in range(int(math.ceil(delka))):
        m = (a[:, 0] >= s) & (a[:, 0] < s + 1)
        if not m.any():
            continue
        b = a[m]
        posun = np.hypot(b[:, 6], b[:, 7])
        rec = {
            "t": s,
            "ostrost": round(float(np.median(b[:, 1]) / ostrost_ref), 2),
            "jas": round(float(b[:, 2].mean()), 1),
            "prepal": round(float(b[:, 3].mean()), 1),
            "tma": round(float(b[:, 4].mean()), 1),
            "pohyb": round(float(b[:, 5].mean() / pohyb_ref), 2),
            "svenk": round(float(np.abs(np.mean(b[:, 6:8], axis=0)).max()), 2),
            "tres": round(float(np.std(posun)), 2) if len(posun) > 1 else 0.0,
        }
        vlajky = []
        if rec["ostrost"] < 0.35:
            vlajky.append("neostre")
        if rec["jas"] < 28 or rec["tma"] > 60:
            vlajky.append("tma")
        if rec["prepal"] > 8:
            vlajky.append("prepal")
        if rec["tres"] > 2.5:
            vlajky.append("tres")
        if rec["svenk"] > 4:
            vlajky.append("svenk")
        rec["vlajky"] = vlajky
        sekundy.append(rec)
    return sekundy


def archy(proxy: Path, z: dict, sync: dict, sekundy, krok: float, cil_dir: Path):
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 15)
    except OSError:
        font = ImageFont.load_default()
    cap = cv2.VideoCapture(str(proxy))
    delka = z["trvani"]
    casy = list(np.arange(krok / 2, delka, krok))
    s = sync.get(z["id"]) if sync else None
    vlajky = {r["t"]: r["vlajky"] for r in sekundy}
    sl, rd, w, h = 6, 8, 256, 144
    na_arch = sl * rd
    soubory = []
    for a_i in range(math.ceil(len(casy) / na_arch)):
        kus = casy[a_i * na_arch:(a_i + 1) * na_arch]
        arch = Image.new("RGB", (sl * w, math.ceil(len(kus) / sl) * (h + 22)), (14, 14, 18))
        d = ImageDraw.Draw(arch)
        for j, t in enumerate(kus):
            cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
            ok, snimek = cap.read()
            x, y = (j % sl) * w, (j // sl) * (h + 22)
            if ok:
                im = Image.fromarray(cv2.cvtColor(cv2.resize(snimek, (w, h)), cv2.COLOR_BGR2RGB))
                arch.paste(im, (x, y))
            t_ref = t * (1 + s["b"]) + s["a"] if s and s.get("stav") != "nenalezeno" else None
            v = vlajky.get(int(t), [])
            barva = (255, 120, 90) if v else (235, 235, 235)
            zkratky = {"neostre": "N", "tma": "T", "prepal": "P", "tres": "R", "svenk": "S"}
            popis = f"{cas(t)}  ref {cas(t_ref)}" + (f"  {''.join(zkratky[x] for x in v)}" if v else "")
            d.text((x + 4, y + h + 2), popis, fill=barva, font=font)
        cesta = cil_dir / f"{z['id']}_{a_i + 1:02d}.jpg"
        arch.save(cesta, quality=85)
        soubory.append(cesta.name)
    cap.release()
    return soubory


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dilna", type=Path)
    ap.add_argument("--krok-nahledu", type=float, default=0, help="s mezi náhledy (0 = podle délky)")
    ap.add_argument("--jen", nargs="*")
    a = ap.parse_args()
    dilna = a.dilna.resolve()
    material = json.loads((dilna / "material.json").read_text(encoding="utf-8"))
    sync = {}
    if (dilna / "sync.json").exists():
        sync = json.loads((dilna / "sync.json").read_text(encoding="utf-8"))["soubory"]
    (dilna / "analyza").mkdir(exist_ok=True)
    (dilna / "nahledy").mkdir(exist_ok=True)
    for z in material["soubory"]:
        if z["typ"] != "video" or not z.get("proxy") or (a.jen and z["id"] not in a.jen):
            continue
        proxy = dilna / z["proxy"]
        vzorky, delka = analyzuj(proxy)
        sekundy = po_sekundach(vzorky, delka)
        krok = a.krok_nahledu or (4 if delka < 600 else 10)
        listy = archy(proxy, z, sync, sekundy, krok, dilna / "nahledy")
        pouzitelne = sum(1 for r in sekundy if not set(r["vlajky"]) & {"neostre", "tma", "tres"})
        vystup = {"id": z["id"], "trvani": delka, "sekundy": sekundy, "archy": listy,
                  "pouzitelne_s": pouzitelne}
        (dilna / "analyza" / f"obraz_{z['id']}.json").write_text(json.dumps(vystup, ensure_ascii=False), encoding="utf-8")
        cetnost = {}
        for r in sekundy:
            for v in r["vlajky"]:
                cetnost[v] = cetnost.get(v, 0) + 1
        print(f"{z['id']:28s} {delka/60:5.1f} min, bez vady {pouzitelne}/{len(sekundy)} s, vlajky {cetnost}, archů {len(listy)}")


if __name__ == "__main__":
    main()
