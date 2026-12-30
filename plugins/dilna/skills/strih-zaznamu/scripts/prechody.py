#!/usr/bin/env python3
"""Hladké hudební přechody: skok mezi zvukovými úseky tam, kde hudba na obou stranách hraje skoro totéž.

Stejný princip jako „Infinite Jukebox“: zvuk se rozdělí na doby, každá doba dostane otisk (harmonie
chroma, barva zvuku MFCC, hlasitost). Pro přechod z úseku A do úseku B hledá dvojici dob (konec A, začátek B)
na stejném místě v taktu, kolem které si hudba odpovídá několik dob dozadu i dopředu. Posluchač pak skok
nepozná: hudba pokračuje, jako by se nic nestalo. Krátké prolnutí (výchozí 0,08 s) jen proti lupnutí.

Mění v strih.json od/do sousedních úseků ze stejného zdroje a jejich "prolnuti"; původní soubor uloží jako
strih_pred_prechody.json. Pak spustit na_doby.py (bez --zvuk): hranice záběrů přichytí na nové přechody.
Shoda 1,0 = stejná hudba; pod 0,80 bude skok slyšet: vybrat jiné místo plánu (vypíše nejlepší kandidáty).
Zpěv (demucs htdemucs, lokálně na CPU): skok jen do pauzy ve zpěvu, jinak utne slovo a je slyšet vždy
(zkouška 20. 11.: shoda 0,92–0,95, ale skok byl pořád slyšet, protože utnul „girl“ a sólo uprostřed fráze).

Použití: prechody.py <dilna> [--strih strih.json] [--okno 6] [--kontext 3] [--prolnuti 0.08] [--zkus]
"""
import argparse
import json
import shutil
import sys
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf

SR = 22050


def otisky_dob(y, doby):
    """Otisk každé doby: chroma (harmonie), MFCC (barva), hlasitost; normalizované pro kosinovou podobnost."""
    hop = 256
    chroma = librosa.feature.chroma_cqt(y=y, sr=SR, hop_length=hop)
    mfcc = librosa.feature.mfcc(y=y, sr=SR, n_mfcc=13, hop_length=hop)[1:]
    rms = librosa.feature.rms(y=y, hop_length=hop)
    ramce = librosa.time_to_frames(np.asarray(doby), sr=SR, hop_length=hop)
    ramce = np.clip(ramce, 0, chroma.shape[1] - 1)
    meze = list(ramce) + [chroma.shape[1]]
    vys = []
    for a, b in zip(meze[:-1], meze[1:]):
        b = max(b, a + 1)
        vys.append(np.concatenate([chroma[:, a:b].mean(axis=1), mfcc[:, a:b].mean(axis=1), rms[:, a:b].mean(axis=1)]))
    F = np.array(vys)
    F[:, 12:] = (F[:, 12:] - F[:, 12:].mean(axis=0)) / (F[:, 12:].std(axis=0) + 1e-9)  # MFCC a hlasitost: z-skóre
    F[:, :12] = F[:, :12] / (np.linalg.norm(F[:, :12], axis=1, keepdims=True) + 1e-9)
    F[:, 12:] *= 0.35  # harmonie váží víc než barva
    return F / (np.linalg.norm(F, axis=1, keepdims=True) + 1e-9)


def zpev_na_dobach(y, doby, rozsahy):
    """Síla zpěvu na každé době (demucs htdemucs, CPU) v zadaných časových rozsazích; mimo ně None.
    Vrací poměr síly zpěvu k celému zvuku v té době (0 = bez zpěvu, kolem 0,5 a víc = zpívá se)."""
    import torch
    from demucs.apply import apply_model
    from demucs.pretrained import get_model
    model = get_model("htdemucs")
    model.eval()
    sila = [None] * len(doby)
    for od, do in rozsahy:
        a, b = max(0, int(od * SR)), min(len(y), int(do * SR))
        if b - a < SR:
            continue
        kus = librosa.resample(y[a:b], orig_sr=SR, target_sr=44100)
        wav = torch.tensor(np.stack([kus, kus]), dtype=torch.float32)
        ref = wav.mean(0)
        wav = (wav - ref.mean()) / (ref.std() + 1e-8)
        with torch.no_grad():
            zdroje = apply_model(model, wav[None], device="cpu", split=True, overlap=0.25, progress=False)[0]
        hlas = (zdroje[model.sources.index("vocals")].mean(0) * (ref.std() + 1e-8)).numpy()
        hlas = librosa.resample(hlas, orig_sr=44100, target_sr=SR)
        for i, tb in enumerate(doby):
            if od <= tb < do and (i + 1 >= len(doby) or doby[i + 1] <= do):
                d0 = int((tb - od) * SR)
                d1 = int(((doby[i + 1] if i + 1 < len(doby) else tb + 0.4) - od) * SR)
                usek = hlas[max(0, d0):max(d0 + 1, d1)]
                mix = y[a + max(0, d0):a + max(d0 + 1, d1)]
                if len(usek) and len(mix):
                    # poměr zpěvu k celému zvuku v té době: nezávisí na délce okna ani na hlasitosti nahrávky
                    sila[i] = float(min(1.0, np.sqrt(np.mean(usek ** 2)) / (np.sqrt(np.mean(mix ** 2)) + 1e-6)))
                else:
                    sila[i] = 0.0
    return sila


def poloha_v_taktu(doby, prvni):
    if not prvni:
        return [None] * len(doby)
    poloha, k = [], -1
    prvni = sorted(prvni)
    for t in doby:
        while k + 1 < len(prvni) and prvni[k + 1] <= t + 0.03:
            k += 1
        if k < 0:
            poloha.append(None)
        else:
            poloha.append(sum(1 for x in doby if prvni[k] - 0.03 <= x < t - 0.03))
    return poloha


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dilna", type=Path)
    ap.add_argument("--strih", default="strih.json")
    ap.add_argument("--okno", type=float, default=6.0, help="jak daleko od plánu hledat (s)")
    ap.add_argument("--kontext", type=int, default=3, help="kolik dob na každou stranu musí sedět")
    ap.add_argument("--prolnuti", type=float, default=0.08)
    ap.add_argument("--min-useku", type=float, default=3.0)
    ap.add_argument("--zkus", action="store_true")
    ap.add_argument("--mapa", action="store_true", help="vypsat hladké skoky v celé nahrávce (pro plánování)")
    ap.add_argument("--min-skok", type=float, default=8.0)
    ap.add_argument("--bez-zpevu", action="store_true", help="neoddělovat zpěv (demucs); skok pak může utnout slovo")
    ap.add_argument("--prah-zpevu", type=float, default=0.2, help="poměr zpěvu k celku nad prahem = zpívá se (2 doby kolem skoku)")
    a = ap.parse_args()
    dilna = a.dilna.resolve()
    cesta = dilna / a.strih
    strih = json.loads(cesta.read_text(encoding="utf-8"))
    material = json.loads((dilna / "material.json").read_text(encoding="utf-8"))
    sync = json.loads((dilna / "sync.json").read_text(encoding="utf-8"))
    ref = sync["reference"]
    zvuk = json.loads((dilna / "analyza" / f"zvuk_{ref}.json").read_text(encoding="utf-8"))
    doby, prvni = zvuk["doby"], zvuk.get("prvni_doby", [])
    if len(doby) < 16:
        sys.exit("Málo dob: nejdřív analyza_zvuku.py")
    z = next(x for x in material["soubory"] if x["id"] == ref)
    y, sr = sf.read(dilna / z["wav"], dtype="float32")
    if y.ndim > 1:
        y = y.mean(axis=1)
    F = otisky_dob(y, doby)
    pol = poloha_v_taktu(doby, prvni)
    t = np.asarray(doby)
    k = a.kontext
    zpev = [None] * len(doby)
    if a.mapa and not a.bez_zpevu:
        zpev = zpev_na_dobach(y, doby, [(0, len(y) / SR)])
    if a.mapa:  # všechny hladké skoky vpřed na první době taktu (shoda >= 0,9), shluky po 2 s
        nalez = []
        for ia in range(k, len(doby) - k):
            if pol[ia] not in (0, None):
                continue
            for jb in range(ia + 1, len(doby) - k):
                if t[jb] - t[ia] < a.min_skok or (pol[jb] not in (0, None)):
                    continue
                s = float(np.mean([F[ia + d] @ F[jb + d] for d in range(-k, k)]))
                if s >= 0.9:
                    zp = [zpev[x] for x in (ia - 2, ia - 1, ia, ia + 1, jb - 2, jb - 1, jb, jb + 1) if 0 <= x < len(zpev) and zpev[x] is not None]
                    if zp and max(zp) > a.prah_zpevu:
                        continue  # skok by utnul zpěv
                    nalez.append((s, t[ia], t[jb]))
        nalez.sort(reverse=True)
        vybrane = []
        for s, ta, tb in nalez:
            if all(abs(ta - x[1]) > 2 or abs(tb - x[2]) > 2 for x in vybrane):
                vybrane.append((s, ta, tb))
        print("Hladké skoky v pauze zpěvu (z -> do, shoda), podle času odkud:" if not a.bez_zpevu else
              "Hladké skoky (bez ohledu na zpěv), podle času odkud:")
        for s, ta, tb in sorted(vybrane, key=lambda x: x[1]):
            print(f"  {int(ta // 60)}:{ta % 60:05.2f} -> {int(tb // 60)}:{tb % 60:05.2f}  ({s:.2f}, vynechá {tb - ta:.0f} s)")
        return
    useky = strih["zvuk"]["useky"]
    zmeny = []
    if not a.bez_zpevu:
        rozsahy = []
        for i in range(len(useky) - 1):
            rozsahy.append((useky[i]["do"] - a.okno - 3, useky[i]["do"] + a.okno + 3))
            rozsahy.append((useky[i + 1]["od"] - a.okno - 3, useky[i + 1]["od"] + a.okno + 3))
        zpev = zpev_na_dobach(y, doby, rozsahy)
    for i in range(len(useky) - 1):
        A, B = useky[i], useky[i + 1]
        if A.get("zdroj", ref) != ref or B.get("zdroj", ref) != ref:
            continue
        kand_a = [ia for ia in range(k, len(doby) - k) if abs(t[ia] - A["do"]) <= a.okno and t[ia] - A["od"] >= a.min_useku]
        kand_b = [jb for jb in range(k, len(doby) - k) if abs(t[jb] - B["od"]) <= a.okno and B["do"] - t[jb] >= a.min_useku]
        vysledky = []
        for ia in kand_a:
            for jb in kand_b:
                if abs(t[jb] - t[ia]) < 4 * a.kontext * (60 / (zvuk.get("tempo") or 120)):
                    continue  # to by nebyl skok, jen posun o pár dob
                if pol[ia] is not None and pol[jb] is not None and pol[ia] != pol[jb]:
                    continue
                s = float(np.mean([F[ia + d] @ F[jb + d] for d in range(-k, k)]))
                if pol[ia] == 0:
                    s += 0.02  # přednost první době taktu
                zp = [zpev[x] for x in (ia - 2, ia - 1, ia, ia + 1, jb - 2, jb - 1, jb, jb + 1) if 0 <= x < len(zpev) and zpev[x] is not None]
                if zp and max(zp) > a.prah_zpevu:
                    s -= 0.3  # skok uprostřed zpěvu je slyšet vždy
                vysledky.append((s, ia, jb))
        if not vysledky:
            print(f"přechod {i+1}->{i+2}: žádný kandidát v okně ±{a.okno} s, nechávám")
            continue
        vysledky.sort(reverse=True)
        puvodni = None
        ia0 = int(np.argmin(np.abs(t - A["do"])))
        jb0 = int(np.argmin(np.abs(t - B["od"])))
        if k <= ia0 < len(doby) - k and k <= jb0 < len(doby) - k:
            puvodni = float(np.mean([F[ia0 + d] @ F[jb0 + d] for d in range(-k, k)]))
        s, ia, jb = vysledky[0]
        d = a.prolnuti
        A_do, B_od = round(t[ia] + d / 2, 3), round(t[jb] - d / 2, 3)
        zp = [zpev[x] for x in (ia - 2, ia - 1, ia, ia + 1, jb - 2, jb - 1, jb, jb + 1) if 0 <= x < len(zpev) and zpev[x] is not None]
        zpiva = bool(zp) and max(zp) > a.prah_zpevu
        verdikt = ("BUDE SLYŠET: skok utne zpěv, přechod dej do mezihry nebo přes potlesk" if zpiva else
                   "hladký" if s >= 0.9 else ("ujde" if s >= 0.8 else "BUDE SLYŠET, zvaž jiné místo plánu"))
        print(f"přechod {i+1}->{i+2}: {A['do']:.2f} -> {B['od']:.2f} s (shoda {puvodni if puvodni is None else round(puvodni, 2)})"
              f"  =>  {A_do:.2f} -> {B_od:.2f} s, shoda {s:.2f} ({verdikt}), takt {pol[ia]}")
        if s < 0.8:
            for s2, ia2, jb2 in vysledky[1:4]:
                print(f"     další kandidát: {t[ia2]:.2f} -> {t[jb2]:.2f} s, shoda {s2:.2f}")
        zmeny.append((i, A_do, B_od, d))
    if a.zkus or not zmeny:
        return
    shutil.copy(cesta, cesta.with_name(cesta.stem + "_pred_prechody.json"))
    for i, A_do, B_od, d in zmeny:
        useky[i]["do"] = A_do
        useky[i + 1]["od"] = B_od
        useky[i + 1]["prolnuti"] = d
    cesta.write_text(json.dumps(strih, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Zapsáno {cesta}; teď na_doby.py (bez --zvuk) a render.py")


if __name__ == "__main__":
    main()
