#!/usr/bin/env python3
"""Mapa záběrů pro plánování: řádek = úsek času reference, sloupec = kamera.
Buňka: typ záběru, kdo, síla z logu Argonu (1–5) a technické vady z analýzy obrazu (N T P R S).
Poslední sloupec: co zní (skladba, potlesk, řeč) a hlasitost.

Výstup: dilna/analyza/mapa.md
Použití: mapa.py <dilna> [--krok 10] [--od 0] [--do KONEC]
"""
import argparse
import json
from pathlib import Path

ZKR_ZABER = {"celek": "C", "polocelek": "PC", "detail": "D", "velky_detail": "VD", "publikum": "PUB",
             "exterier": "EXT", "jine": "?"}
ZKR_VAD = {"neostre": "N", "tma": "T", "prepal": "P", "tres": "R", "svenk": "S"}


def cas(t):
    m, s = divmod(max(0, t), 60)
    return f"{int(m)}:{int(s):02d}"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dilna", type=Path)
    ap.add_argument("--krok", type=float, default=10)
    ap.add_argument("--od", type=float, default=0)
    ap.add_argument("--do", type=float)
    a = ap.parse_args()
    dilna = a.dilna.resolve()
    material = json.loads((dilna / "material.json").read_text(encoding="utf-8"))
    sync = json.loads((dilna / "sync.json").read_text(encoding="utf-8"))
    ref_id, s = sync["reference"], sync["soubory"]
    konec = a.do or sync.get("reference_trvani") or max(z["trvani"] for z in material["soubory"])

    kamery = []
    for z in material["soubory"]:
        if z["typ"] != "video" or z["id"] not in s or s[z["id"]]["stav"] == "nenalezeno":
            continue
        ob = dilna / "analyza" / f"obraz_{z['id']}.json"
        lg = dilna / "analyza" / f"log_{z['id']}.json"
        kamery.append({
            "z": z, "s": s[z["id"]],
            "obraz": {r["t"]: r for r in json.loads(ob.read_text())["sekundy"]} if ob.exists() else {},
            "log": json.loads(lg.read_text())["useky"] if lg.exists() else [],
        })
    zvuk = {}
    zp = dilna / "analyza" / f"zvuk_{ref_id}.json"
    if zp.exists():
        zvuk = json.loads(zp.read_text())

    hlavicka = "| ref | " + " | ".join(k["z"]["id"] for k in kamery) + " | zvuk |"
    radky = ["# Mapa záběrů", "",
             "Buňka: záběr (C celek, PC polocelek, D detail, VD velký detail, PUB publikum, EXT exteriér), kdo, "
             "síla 1–5 z Argonu; vady: N neostré, T tma, P přepal, R třes, S švenk. Prázdné = kamera nenatáčí.", "",
             hlavicka, "|" + "---|" * (len(kamery) + 2)]
    t = a.od
    while t < konec:
        t1 = min(t + a.krok, konec)
        bunky = []
        for k in kamery:
            st = k["s"]
            f0 = (t - st["a"]) / (1 + st["b"])
            f1 = (t1 - st["a"]) / (1 + st["b"])
            if f1 <= 0 or f0 >= k["z"]["trvani"]:
                bunky.append("")
                continue
            vady = {}
            for sec in range(int(max(0, f0)), int(min(k["z"]["trvani"], f1)) + 1):
                for v in k["obraz"].get(sec, {}).get("vlajky", []):
                    vady[v] = vady.get(v, 0) + 1
            delka = max(1, f1 - f0)
            vady_txt = "".join(ZKR_VAD[v] for v, n in vady.items() if n / delka >= 0.4)
            prekryv = [u for u in k["log"] if u.get("od", 0) < f1 and u.get("do", 0) > f0]
            if prekryv:
                u = max(prekryv, key=lambda u: min(u["do"], f1) - max(u["od"], f0))
                sila = max(int(x.get("sila", 0) or 0) for x in prekryv)
                popis = f"{ZKR_ZABER.get(u.get('zaber', ''), u.get('zaber', ''))} {u.get('kdo', '')[:22]} {sila}"
            else:
                popis = "·"
            bunky.append((popis + (f" {vady_txt}" if vady_txt else "")).strip())
        co_zni = ""
        if zvuk:
            typy = [u["typ"] for u in zvuk.get("useky", []) if u["od"] < t1 and u["do"] > t]
            i0, i1 = int(t / zvuk["krok_db"]), int(t1 / zvuk["krok_db"])
            db = zvuk["db"][i0:i1]
            co_zni = f"{'/'.join(dict.fromkeys(typy)) or '-'} {max(db):.0f} dB" if db else "/".join(typy)
        radky.append(f"| {cas(t)} | " + " | ".join(bunky) + f" | {co_zni} |")
        t = t1
    (dilna / "analyza" / "mapa.md").write_text("\n".join(radky) + "\n", encoding="utf-8")
    print(f"Mapa: {dilna / 'analyza' / 'mapa.md'} ({len(radky) - 6} řádků, {len(kamery)} kamer)")


if __name__ == "__main__":
    main()
