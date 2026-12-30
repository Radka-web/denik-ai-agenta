#!/usr/bin/env python3
"""Analýza zvuku: hlasitost, doby a první doby taktů, potlesk/jásot/řeč/hudba, úseky programu.

- doby: Beat This! (CPJKU, MIT, GPU), bez něj librosa (jen doby, bez taktů)
- štítky: AST model MIT/ast-finetuned-audioset (transformers), okna 4 s s krokem 2 s
- úseky: hudba / potlesk / řeč / ticho; skladby = souvislá hudba delší než --min-skladba s

Potlesk a reakce publika slyší líp kamera mířící do sálu než pult: pusť i na ni (--zdroj ID).
Výstup: dilna/analyza/zvuk_<id>.json a přehled úseků na výstup.
Použití: analyza_zvuku.py <dilna> [--zdroj ID] [--bez-stitku] [--min-skladba 60]
"""
import argparse
import json
import os
import sys
import warnings
from pathlib import Path

os.environ.setdefault("TQDM_DISABLE", "1")
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
warnings.filterwarnings("ignore", message=".*CUDA initialization.*")

import numpy as np
import soundfile as sf

TRIDY = {"hudba": ["Music", "Singing", "Musical instrument"], "potlesk": ["Applause", "Clapping", "Cheering", "Crowd"],
         "rec": ["Speech", "Conversation", "Narration, monologue"], "smich": ["Laughter"]}


def cas(t):
    m, s = divmod(t, 60)
    return f"{int(m)}:{s:04.1f}"


def hlasitost(y, sr, krok=0.5):
    n = int(sr * krok)
    bloky = len(y) // n
    rms = np.sqrt(np.mean(y[: bloky * n].reshape(bloky, n) ** 2, axis=1) + 1e-12)
    return [round(float(20 * np.log10(r)), 1) for r in rms]


def doby(cesta: Path, y, sr):
    try:
        import torch
        from beat_this.inference import File2Beats
        zarizeni = "cuda" if torch.cuda.is_available() else "cpu"
        f2b = File2Beats(checkpoint_path="final0", device=zarizeni, dbn=False)
        b, db = f2b(str(cesta))
        return [round(float(x), 3) for x in b], [round(float(x), 3) for x in db], f"beat_this ({zarizeni})"
    except Exception as e:  # noqa: BLE001
        import librosa
        tempo, b = librosa.beat.beat_track(y=y, sr=sr, units="time")
        return [round(float(x), 3) for x in b], [], f"librosa (Beat This! nedostupný: {str(e)[:80]})"


def stitky(y, sr):
    import librosa
    import torch
    from transformers import pipeline
    zarizeni = 0 if torch.cuda.is_available() else -1
    klas = pipeline("audio-classification", model="MIT/ast-finetuned-audioset-10-10-0.4593", device=zarizeni)
    y16 = librosa.resample(y, orig_sr=sr, target_sr=16000) if sr != 16000 else y
    okno, krok = 4.0, 2.0
    vysledky = []
    t = 0.0
    davka, casy = [], []
    while t + 1.0 < len(y16) / 16000:
        davka.append(y16[int(t * 16000): int((t + okno) * 16000)])
        casy.append(t)
        t += krok
    for i in range(0, len(davka), 16):
        out = klas([{"raw": d, "sampling_rate": 16000} for d in davka[i:i + 16]], top_k=40)
        for t0, o in zip(casy[i:i + 16], out):
            skore = {x["label"]: x["score"] for x in o}
            rec = {k: round(max(skore.get(lbl, 0.0) for lbl in v), 3) for k, v in TRIDY.items()}
            rec["t"] = round(t0 + okno / 2, 1)
            vysledky.append(rec)
    return vysledky


def useky_programu(stit, db, krok_db=0.5, min_skladba=60):
    if not stit:
        return []
    znacky = []
    for r in stit:
        i = int(r["t"] / krok_db)
        tiche = i < len(db) and db[i] < -50
        if tiche:
            znacky.append("ticho")
        else:
            kand = {k: r[k] for k in ("hudba", "potlesk", "rec", "smich")}
            znacky.append(max(kand, key=kand.get))
    # vyhlazení mediánem přes 5 oken
    hladke = []
    for i in range(len(znacky)):
        okoli = znacky[max(0, i - 2): i + 3]
        hladke.append(max(set(okoli), key=okoli.count))
    useky, start = [], 0
    for i in range(1, len(hladke) + 1):
        if i == len(hladke) or hladke[i] != hladke[start]:
            od = max(0.0, stit[start]["t"] - 1.0)
            do = stit[i - 1]["t"] + 1.0
            useky.append({"od": round(od, 1), "do": round(do, 1), "typ": hladke[start]})
            start = i
    for u in useky:
        if u["typ"] == "hudba" and u["do"] - u["od"] >= min_skladba:
            u["typ"] = "skladba"
    return useky


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dilna", type=Path)
    ap.add_argument("--zdroj", help="ID souboru (výchozí reference sync / master)")
    ap.add_argument("--bez-stitku", action="store_true")
    ap.add_argument("--min-skladba", type=float, default=60)
    a = ap.parse_args()
    dilna = a.dilna.resolve()
    material = json.loads((dilna / "material.json").read_text(encoding="utf-8"))
    zid = a.zdroj
    if not zid and (dilna / "sync.json").exists():
        zid = json.loads((dilna / "sync.json").read_text(encoding="utf-8"))["reference"]
    zid = zid or material.get("master")
    z = next(x for x in material["soubory"] if x["id"] == zid)
    wav = dilna / z["wav"]
    y, sr = sf.read(wav, dtype="float32")
    if y.ndim > 1:
        y = y.mean(axis=1)
    print(f"Zdroj {zid}: {len(y)/sr/60:.1f} min")

    db = hlasitost(y, sr)
    # doby počítat z originálu (plné pásmo), ne z 22kHz kopie, když jde přečíst
    b, dbt, metoda = doby(Path(z["cesta"]) if Path(z["cesta"]).suffix.lower() in (".wav", ".flac", ".mp3", ".aif", ".aiff") else wav, y, sr)
    tempo = round(60 / float(np.median(np.diff(b))), 1) if len(b) > 2 else None
    print(f"Doby: {len(b)}, první doby taktu: {len(dbt)}, tempo ~{tempo} BPM ({metoda})")
    stit = []
    if not a.bez_stitku:
        try:
            stit = stitky(y, sr)
        except Exception as e:  # noqa: BLE001
            print(f"Štítky přeskočeny: {e}")
    useky = useky_programu(stit, db, min_skladba=a.min_skladba)
    for u in useky:
        print(f"  {cas(u['od'])}–{cas(u['do'])}  {u['typ']}")
    vystup = {"id": zid, "krok_db": 0.5, "db": db, "doby": b, "prvni_doby": dbt, "tempo": tempo,
              "metoda_dob": metoda, "stitky": stit, "useky": useky}
    (dilna / "analyza").mkdir(exist_ok=True)
    (dilna / "analyza" / f"zvuk_{zid}.json").write_text(json.dumps(vystup, ensure_ascii=False), encoding="utf-8")
    print(f"Zapsáno analyza/zvuk_{zid}.json")


if __name__ == "__main__":
    sys.exit(main())
