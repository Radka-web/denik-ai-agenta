#!/usr/bin/env python3
"""Synchronizace kamer podle zvuku ke vztažnému zvuku (pult, jinak nejdelší soubor).

Dvě fáze:
  1. hrubě: korelace obálek nástupů (50 Hz) přes celý soubor  -> posun ±20 ms, jistota PSR
  2. jemně: korelace obálek nástupů ve vyšším rozlišení (~3 ms) v několika oknech po souboru
     -> body (čas v souboru, posun), z nich přímka posun(t) = a + b*t; b = drift hodin kamery

Zapíše dilna/sync.json:
  {"reference": id, "soubory": {id: {"a": s, "b": drift, "drift_ppm": .., "psr": .., "body": [[t, posun, r]],
                                    "stav": "ok|slabe|nenalezeno", "zpozdeni_obrazu_ms": 0}}}
Převod: cas_reference = cas_souboru * (1 + b) + a.

Fyzika: kamera daleko od pódia slyší zvuk později (asi 3 ms na metr), obraz ale vidí hned.
Po sladění podle zvuku pak obraz předbíhá. Zpoždění obrazu se dá zadat ručně na kameru
(pole zpozdeni_obrazu_ms) a render ho započítá. Ověřit okem na detailu úderu nebo akordu.

Použití: synchronizace.py <dilna> [--reference ID] [--okna 5] [--okno-s 45]
"""
import argparse
import json
import sys
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf
from scipy import signal

SR = 22050
HOP_HRUBY = 441   # 50 Hz
HOP_JEMNY = 64    # ~2,9 ms


def nacti(cesta: Path) -> np.ndarray:
    y, sr = sf.read(cesta, dtype="float32", always_2d=False)
    if y.ndim > 1:
        y = y.mean(axis=1)
    if sr != SR:
        y = librosa.resample(y, orig_sr=sr, target_sr=SR)
    return y


def obalka(y: np.ndarray, hop: int) -> np.ndarray:
    o = librosa.onset.onset_strength(y=y, sr=SR, hop_length=hop, n_fft=max(512, hop * 4), center=True)
    o = np.log1p(o)
    o = o - o.mean()
    s = o.std()
    return o / s if s > 0 else o


def psr(c: np.ndarray, p: int, vylouceni: int) -> float:
    maska = np.ones(len(c), bool)
    maska[max(0, p - vylouceni): p + vylouceni + 1] = False
    zbytek = c[maska]
    if len(zbytek) < 10 or zbytek.std() == 0:
        return 0.0
    return float((c[p] - zbytek.mean()) / zbytek.std())


def hruby_posun(ref_env: np.ndarray, env: np.ndarray):
    """Vrátí (posun v s, psr): soubor v čase 0 = reference v čase posun."""
    c = signal.correlate(ref_env, env, mode="full", method="fft")
    lags = signal.correlation_lags(len(ref_env), len(env), mode="full")
    p = int(np.argmax(c))
    jistota = psr(c, p, 25)
    boky = np.r_[c[:max(0, p - 25)], c[p + 26:]]
    nejednoznacny = bool(boky.size and c[p] > 0 and boky.max() >= 0.90 * c[p])
    return lags[p] * HOP_HRUBY / SR, jistota, nejednoznacny


def jemne_body(ref: np.ndarray, y: np.ndarray, posun0: float, okna: int, okno_s: float):
    """Body (t_souboru, posun, r) z oken po souboru, hledání ±0,3 s kolem hrubého posunu."""
    delka = len(y) / SR
    rozsah = 0.3
    prvni = max(0.0, rozsah - posun0) + 1 / SR
    konec = min(delka, len(ref) / SR - rozsah - posun0) - 1 / SR
    okno_s = min(okno_s, konec - prvni)
    if okno_s < 1.5:
        return []
    posledni = max(prvni, konec - okno_s)
    zacatky = np.linspace(prvni, posledni, max(1, okna)) if posledni - prvni > 1 / SR else [prvni]
    body = []
    for t in zacatky:
        t1 = min(delka, t + okno_s)
        r0, r1 = t + posun0 - rozsah, t1 + posun0 + rozsah
        if r0 < 0 or r1 * SR > len(ref):
            continue  # okno mimo referenci
        seg = y[int(t * SR):int(t1 * SR)]
        rseg = ref[int(r0 * SR):int(r1 * SR)]
        e = obalka(seg, HOP_JEMNY)
        re = obalka(rseg, HOP_JEMNY)
        if len(re) <= len(e):
            continue
        c = signal.correlate(re, e, mode="valid", method="fft") / len(e)
        p = int(np.argmax(c))
        if 0 < p < len(c) - 1:  # parabolické zpřesnění
            y0, y1, y2 = c[p - 1], c[p], c[p + 1]
            jm = (y0 - 2 * y1 + y2)
            dp = 0.5 * (y0 - y2) / jm if jm != 0 else 0.0
        else:
            dp = 0.0
        posun = r0 + (p + dp) * HOP_JEMNY / SR - t
        body.append([round(float((t + t1) / 2), 3), round(float(posun), 4), round(float(c[p]), 3)])
    return body


def prolozeni(body):
    dobre = [b for b in body if b[2] >= 0.15]
    if not dobre:
        return None
    t = np.array([b[0] for b in dobre])
    o = np.array([b[1] for b in dobre])
    w = np.array([b[2] for b in dobre])
    if len(dobre) >= 3 and t.max() - t.min() > 60:
        b, a = np.polyfit(t, o, 1, w=w)
        # odolnost: zahodit bod nejvíc mimo přímku, když je mimo o víc než 15 ms
        res = np.abs(o - (a + b * t))
        if res.max() > 0.015 and len(dobre) >= 4:
            k = int(np.argmax(res))
            t, o, w = np.delete(t, k), np.delete(o, k), np.delete(w, k)
            b, a = np.polyfit(t, o, 1, w=w)
        res = np.abs(o - (a + b * t))
        return float(a), float(b), float(res.max()) if len(res) else 0.0
    return float(np.average(o, weights=w)), 0.0, float(np.ptp(o)) if len(o) > 1 else 0.0


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dilna", type=Path)
    ap.add_argument("--reference", help="ID vztažného souboru (výchozí: master z pultu, jinak nejdelší)")
    ap.add_argument("--okna", type=int, default=5)
    ap.add_argument("--okno-s", type=float, default=45.0)
    a = ap.parse_args()

    dilna = a.dilna.resolve()
    material = json.loads((dilna / "material.json").read_text(encoding="utf-8"))
    se_zvukem = [z for z in material["soubory"] if z.get("wav") and not z.get("chyba")]
    if not se_zvukem:
        sys.exit("Žádný soubor se zvukem.")
    ref_id = a.reference or material.get("master") or max(se_zvukem, key=lambda z: z["trvani"])["id"]
    ref_z = next(z for z in se_zvukem if z["id"] == ref_id)
    print(f"Reference: {ref_id} ({ref_z['trvani']/60:.1f} min)")
    ref = nacti(dilna / ref_z["wav"])
    ref_env = obalka(ref, HOP_HRUBY)

    stary = {}
    if (dilna / "sync.json").exists():  # ruční zpoždění obrazu zachovat
        stary = json.loads((dilna / "sync.json").read_text(encoding="utf-8")).get("soubory", {})

    vysledky = {ref_id: {"a": 0.0, "b": 0.0, "drift_ppm": 0.0, "psr": None, "body": [], "stav": "reference",
                         "zpozdeni_obrazu_ms": stary.get(ref_id, {}).get("zpozdeni_obrazu_ms", 0)}}
    for z in se_zvukem:
        if z["id"] == ref_id:
            continue
        y = nacti(dilna / z["wav"])
        posun0, jistota, nejednoznacny = hruby_posun(ref_env, obalka(y, HOP_HRUBY))
        body = jemne_body(ref, y, posun0, a.okna, a.okno_s)
        fit = prolozeni(body)
        if fit is None:
            stav, aa, bb, rozptyl = ("nenalezeno" if jistota < 6 else "slabe"), posun0, 0.0, None
        else:
            aa, bb, rozptyl = fit
            stav = "ok" if jistota >= 8 and rozptyl <= 0.02 else "slabe"
        if nejednoznacny:
            stav = "nenalezeno"
            print(f"{z['id']}: více rovnocenných míst v referenci, ověřit ručně")
        vysledky[z["id"]] = {
            "a": round(aa, 4), "b": bb, "drift_ppm": round(bb * 1e6, 1), "psr": round(jistota, 1),
            "rozptyl_ms": None if rozptyl is None else round(rozptyl * 1000, 1),
            "body": body, "stav": stav,
            "zpozdeni_obrazu_ms": stary.get(z["id"], {}).get("zpozdeni_obrazu_ms", 0),
        }
        konec = aa + z["trvani"] * (1 + bb)
        print(f"{stav:11s} {z['id']:28s} začátek v ref {aa:9.3f} s, konec {konec:9.3f} s, "
              f"PSR {jistota:5.1f}, drift {bb*1e6:7.1f} ppm, rozptyl bodů "
              f"{'-' if rozptyl is None else f'{rozptyl*1000:.1f} ms'}")

    vystup = {"reference": ref_id, "reference_trvani": ref_z["trvani"], "soubory": vysledky}
    (dilna / "sync.json").write_text(json.dumps(vystup, ensure_ascii=False, indent=1), encoding="utf-8")
    spatne = [k for k, v in vysledky.items() if v["stav"] in ("slabe", "nenalezeno")]
    if spatne:
        print("\nZKONTROLOVAT RUČNĚ (poslech, viditelný úder):", ", ".join(spatne))
    print(f"Zapsáno {dilna/'sync.json'}")


if __name__ == "__main__":
    main()
