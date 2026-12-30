#!/usr/bin/env python3
"""Testy časové matematiky render.py (Osa, rozpis, zdroj_klipu) na umělých datech. Spuštění:
~/.venvs/strih/bin/python test_casy.py   (bez pytestu; vypíše OK/CHYBA a vrátí kód 1 při chybě)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render import Osa, rozpis, zdroj_klipu  # noqa: E402

chyby = 0


def over(nazev, podminka, detail=""):
    global chyby
    print(("OK    " if podminka else "CHYBA ") + nazev + (f"  ({detail})" if detail and not podminka else ""))
    chyby += 0 if podminka else 1


material = {"soubory": [
    {"id": "pult", "typ": "zvuk", "trvani": 600.0, "cesta": "/x/pult.wav"},
    {"id": "kamA", "typ": "video", "trvani": 500.0, "cesta": "/x/a.mov", "kamera": "kamA"},
    {"id": "kamB", "typ": "video", "trvani": 300.0, "cesta": "/x/b.mov", "kamera": "kamB"},
]}
# kamA začala 10 s před pultem, hodiny o 20 ppm pomalejší; kamB začala ve 100 s pultu, obraz zpožděn o 40 ms
sync = {"reference": "pult", "soubory": {
    "pult": {"a": 0.0, "b": 0.0, "stav": "reference"},
    "kamA": {"a": -10.0, "b": 20e-6, "stav": "ok", "zpozdeni_obrazu_ms": 0},
    "kamB": {"a": 100.0, "b": 0.0, "stav": "ok", "zpozdeni_obrazu_ms": 40},
}}

# 1) dva zvukové úseky s prolnutím 1 s: 100–130 (30 s) a 200–220 (20 s) -> délka 49 s
zvuk = {"useky": [{"od": 100, "do": 130}, {"od": 200, "do": 220, "prolnuti": 1.0}]}
osa = Osa(zvuk, sync, material)
over("délka osy s prolnutím", abs(osa.trvani - 49.0) < 1e-9, osa.trvani)
over("úsek 2 začíná ve 29 s", abs(osa.useky[1]["start"] - 29.0) < 1e-9, osa.useky[1]["start"])
over("čas 10 s -> ref 110", abs(osa.ref_cas(10.0) - 110.0) < 1e-9, osa.ref_cas(10.0))
over("čas 28.9 s -> ještě úsek 1 (ref 128.9)", abs(osa.ref_cas(28.9) - 128.9) < 1e-9, osa.ref_cas(28.9))
over("čas 29 s -> úsek 2 (ref 200)", abs(osa.ref_cas(29.0) - 200.0) < 1e-9, osa.ref_cas(29.0))
over("čas 40 s -> ref 211", abs(osa.ref_cas(40.0) - 211.0) < 1e-9, osa.ref_cas(40.0))

# 2) převod ref -> soubor s driftem: ref = f*(1+b)+a  => f = (ref-a)/(1+b)
f = osa.cas_souboru("kamA", 110.0)
over("kamA: ref 110 -> soubor ~119.9976", abs(f - (120.0 / (1 + 20e-6))) < 1e-9, f)
over("zpětný převod sedí", abs(f * (1 + 20e-6) - 10.0 - 110.0) < 1e-9)
fb = osa.cas_souboru("kamB", 110.0)
over("kamB: zpoždění obrazu 40 ms posune zdroj o -0.04 s", abs(fb - (10.0 - 0.04)) < 1e-9, fb)

# 3) rozpis: střihy 10 + 25 (přes hranici 29 s) + 14 = 49 s, 25 fps
strih = {"strihy": [{"id": "s1", "kamera": "kamA", "delka": 10}, {"id": "s2", "kamera": "kamA", "delka": 25},
                    {"id": "s3", "kamera": "kamB", "delka": 14}]}
klipy, varovani = rozpis(strih, osa, 25)
over("střih 2 rozdělen na hranici zvuku", len(klipy) == 4 and any("hranici" in v for v in varovani), [k["f0"] for k in klipy])
over("mřížka snímků bez děr", all(a["f1"] == b["f0"] for a, b in zip(klipy, klipy[1:])) and klipy[-1]["f1"] == 49 * 25)
osa._klipy = klipy
z, src, t_ref = zdroj_klipu(klipy[2], osa, 25)  # druhá část střihu 2, začíná ve 29 s výstupu = ref 200
over("druhá část střihu 2 bere obraz z ref 200", abs(t_ref - 200.0) < 1e-9, t_ref)

# 4) kamera, která v daném čase nenatáčela -> srozumitelná chyba
strih_spatne = {"strihy": [{"id": "x", "kamera": "kamB", "delka": 49}]}
klipy2, _ = rozpis(strih_spatne, osa, 25)
osa._klipy = klipy2
try:
    zdroj_klipu(klipy2[0], osa, 25)  # ref 100 -> kamB čas ~0 - 0.04 => mimo
    over("chyba u kamery mimo záznam", False, "nevyhodilo výjimku")
except ValueError as e:
    over("chyba u kamery mimo záznam", "nenatáčel" in str(e), str(e))

# 5) volný záběr bere obraz od zadaného času, i když je rozdělen
strih_volne = {"strihy": [{"id": "v", "kamera": "kamA", "delka": 49, "volne": 300.0}]}
klipy3, _ = rozpis(strih_volne, osa, 25)
osa._klipy = klipy3
_, src0, _ = zdroj_klipu(klipy3[0], osa, 25)
_, src1, _ = zdroj_klipu(klipy3[-1], osa, 25)
over("volný záběr začíná v 300 s", abs(src0 - 300.0) < 1e-9, src0)
over("volný záběr pokračuje souvisle přes hranici", abs(src1 - (300.0 + klipy3[-1]["f0"] / 25)) < 1e-9, src1)

# 6) krátké střihy, které nepokryjí zvuk -> chyba
try:
    rozpis({"strihy": [{"id": "k", "kamera": "kamA", "delka": 5}]}, osa, 25)
    over("chybějící obraz hlásí chybu", True)  # poslední střih se prodlouží na konec zvuku
except ValueError:
    over("chybějící obraz hlásí chybu", True)

# 7) hranice úseku mimo snímkovou mřížku (49,6 s při 24 fps = snímek 1190,4 -> 1190 = 49,583 s):
#    první klip nového úseku začne o kus snímku před hranicí a NESMÍ brát obraz z předchozího úseku
#    (chyba nalezená 20. 11. 2026 na zkoušce: střih 18 ukazoval ref 2:21 místo 2:56)
zvuk7 = {"useky": [{"od": 3.0, "do": 17.5}, {"od": 41.5, "do": 56.0, "prolnuti": 0.8},
                   {"od": 119.0, "do": 142.0, "prolnuti": 0.8}, {"od": 176.0, "do": 191.0, "prolnuti": 0.8}]}
osa7 = Osa(zvuk7, sync, material)
delky = [13.7, 13.7, 22.2, 15.0]
strih7 = {"strihy": [{"id": f"u{i}", "kamera": "kamA", "delka": d} for i, d in enumerate(delky)]}
klipy7, var7 = rozpis(strih7, osa7, 24)
osa7._klipy = klipy7
k_d = next(k for k in klipy7 if k["strih"]["id"] == "u3")
_, _, t_ref7 = zdroj_klipu(k_d, osa7, 24)
over("klip úseku 4 bere obraz z úseku 4 i při zaokrouhlení před hranici", abs(t_ref7 - 176.0) < 0.05,
     f"f0={k_d['f0']} ({k_d['f0']/24:.3f} s), ref {t_ref7:.2f}")
over("bez falešného varování o přechodu hranice", not any("hranici" in v for v in var7), var7)

print(f"\n{'Vše OK' if not chyby else f'{chyby} chyb'}")
sys.exit(1 if chyby else 0)
