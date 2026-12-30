#!/usr/bin/env python3
"""Přichycení střihů na hudbu: hranice záběrů na nejbližší dobu (přednostně první dobu taktu),
s volbou --zvuk i začátky a konce zvukových úseků na první doby taktu, ať navazují v rytmu.

Bere doby z dilna/analyza/zvuk_<reference>.json (analyza_zvuku.py). Mění jen délky střihů a
od/do zvukových úseků; původní strih.json uloží vedle jako strih_pred_dobami.json.

Použití: na_doby.py <dilna> [--strih strih.json] [--tolerance 0.25] [--takt 0.4] [--zvuk] [--zkus]
"""
import argparse
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render import Osa  # noqa: E402


def nejblizsi(t, rada, tol):
    if not rada:
        return None
    x = min(rada, key=lambda b: abs(b - t))
    return x if abs(x - t) <= tol else None


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dilna", type=Path)
    ap.add_argument("--strih", default="strih.json")
    ap.add_argument("--tolerance", type=float, default=0.25, help="max posun na dobu (s)")
    ap.add_argument("--takt", type=float, default=0.4, help="max posun na první dobu taktu (s)")
    ap.add_argument("--zvuk", action="store_true", help="i hranice zvukových úseků na první doby")
    ap.add_argument("--min-delka", type=float, default=0.8)
    ap.add_argument("--zkus", action="store_true", help="jen vypsat, nic nezapisovat")
    a = ap.parse_args()
    dilna = a.dilna.resolve()
    cesta = dilna / a.strih
    strih = json.loads(cesta.read_text(encoding="utf-8"))
    material = json.loads((dilna / "material.json").read_text(encoding="utf-8"))
    sync = json.loads((dilna / "sync.json").read_text(encoding="utf-8"))
    ref = sync["reference"]
    zvuk = json.loads((dilna / "analyza" / f"zvuk_{ref}.json").read_text(encoding="utf-8"))
    doby, prvni = zvuk.get("doby", []), zvuk.get("prvni_doby", [])
    zmeny = []

    if a.zvuk:
        for i, u in enumerate(strih["zvuk"]["useky"]):
            if u.get("zdroj", ref) != ref:
                continue
            for klic in ("od", "do"):
                cil = nejblizsi(float(u[klic]), prvni, a.takt) or nejblizsi(float(u[klic]), doby, a.tolerance)
                if cil is not None and abs(cil - u[klic]) > 0.01:
                    zmeny.append(f"zvukový úsek {i+1} {klic}: {u[klic]:.2f} -> {cil:.2f}")
                    u[klic] = round(cil, 3)

    osa = Osa(strih["zvuk"], sync, material)
    hranice, t = [], 0.0
    for s in strih["strihy"][:-1]:
        t += float(s["delka"])
        hranice.append(t)
    if osa.trvani + 1e-6 < len(strih["strihy"]) * a.min_delka:
        sys.exit("Zvuk je pro počet střihů a jejich minimální délku příliš krátký")
    nove = []
    def pridej(cil, puvodni):
        dolni = (nove[-1] if nove else 0.0) + a.min_delka
        horni = osa.trvani - (len(hranice) - len(nove)) * a.min_delka
        hran = cil if dolni - 1e-9 <= cil <= horni + 1e-9 else min(horni, max(dolni, puvodni))
        nove.append(hran)
        if abs(hran - puvodni) >= 0.0005:
            zmeny.append(f"hranice {len(nove)}: {puvodni:.3f} -> {hran:.3f} s")
    prechody = osa.hranice()  # začátky zvukových úseků ve výsledku (už na prvních dobách, když --zvuk)
    for i, b in enumerate(hranice):
        if b >= osa.trvani:
            pridej(b, b)
            continue
        blizky = [h for h in prechody if abs(h - b) <= 0.6]
        if blizky:  # střih u přechodu zvuku patří přesně na přechod, jinak vznikne skok o pár snímků
            nb = min(blizky, key=lambda h: abs(h - b))
            pridej(nb, b)
            continue
        idx = osa.vlastnik(b)
        u = osa.useky[idx]
        if u["zdroj"] != ref:
            pridej(b, b)
            continue
        t_ref = osa.ref_cas(b)
        cil = nejblizsi(t_ref, prvni, a.takt)
        druh = "takt"
        if cil is None:
            cil, druh = nejblizsi(t_ref, doby, a.tolerance), "doba"
        if cil is None:
            pridej(b, b)
            continue
        nb = b + (cil - t_ref)
        pridej(nb if osa.vlastnik(nb) == idx else b, b)
    predchozi = 0.0
    for s, b in zip(strih["strihy"][:-1], nove):
        s["delka"] = round(b - predchozi, 3)
        predchozi = b
    strih["strihy"][-1]["delka"] = round(max(a.min_delka, osa.trvani - predchozi), 3)

    for z in zmeny:
        print(z)
    print(f"{len(zmeny)} změn")
    if a.zkus or not zmeny:
        return
    shutil.copy(cesta, cesta.with_name(cesta.stem + "_pred_dobami.json"))
    cesta.write_text(json.dumps(strih, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Zapsáno {cesta}")


if __name__ == "__main__":
    main()
