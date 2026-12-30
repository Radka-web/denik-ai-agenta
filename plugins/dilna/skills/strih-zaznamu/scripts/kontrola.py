#!/usr/bin/env python3
"""Kontrola návrhu: formát, hlasitost, černé a zamrzlé úseky, a synchron každého střihu.

Synchron: u každého synchronního střihu vezme vlastní zvuk kamery v čase, ze kterého render bral obraz,
a porovná ho se zvukem, který v tu chvíli opravdu zní ve VÝSLEDNÉM videu (ne s výpočtem renderu, ten by
chybu výpočtu nenašel). Posun nad 1 snímek nebo slabá korelace = obraz nesedí na zvuk.
(Fyzikální zpoždění zvuku u vzdálené kamery tím odhalit nejde, to se ověřuje okem.)
Volitelně --argon: Gemini 4 Argon (AGY) zhlédne návrh se zvukem a vypíše, co by vadilo divákovi.

Výstup: dilna/vystup/<nazev>_kontrola_vNN.md
Použití: kontrola.py <dilna> [--strih strih.json] [--argon]
"""
import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf
from scipy import signal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render import Osa, rozpis, zdroj_klipu, cas, filtr_obrazu, ma_pohyb, snimek_kamery  # noqa: E402

SR = 22050


def obalka(y, hop=64):
    o = np.log1p(librosa.onset.onset_strength(y=y, sr=SR, hop_length=hop, n_fft=512))
    o = o - o.mean()
    return o / (o.std() or 1)


def posun_ms(kamera_wav, src_od, vystup_wav, out_od, delka, rozsah=0.3):
    """Zbytkový posun (ms) a korelace: okno zvuku kamery od src_od proti zvuku výsledku od out_od."""
    konec_k = sf.info(kamera_wav).frames / SR
    konec_v = sf.info(vystup_wav).frames / SR
    # Tentýž vnitřní kus na obou osách, na výstupu místo pro ±rozsah.
    od = max(0.0, -src_od, rozsah - out_od)
    do = min(delka, konec_k - src_od, konec_v - out_od - rozsah)
    if do - od < 1.5:
        return None, 0.0
    src_od, out_od, delka = src_od + od, out_od + od, do - od
    r0 = max(0.0, out_od - rozsah)
    yk, _ = sf.read(kamera_wav, start=round(src_od * SR), frames=round(delka * SR), dtype="float32")
    yv, _ = sf.read(vystup_wav, start=round(r0 * SR), frames=round((delka + 2 * rozsah) * SR), dtype="float32")
    if len(yk) < SR * 1.5 or len(yv) <= len(yk):
        return None, 0.0
    ek, ev = obalka(yk), obalka(yv)
    if len(ev) <= len(ek):
        return None, 0.0
    c = signal.correlate(ev, ek, mode="valid", method="fft") / len(ek)
    p = int(np.argmax(c))
    return round((r0 + p * 64 / SR - out_od) * 1000, 1), round(float(c[p]), 2)


def snimek(cesta, t, vf, fps=None):
    """Šedý snímek 160x90 jako numpy pole (vf = filtr před zmenšením)."""
    seek = ["-ss", f"{max(0.0, t):.6f}"]
    if fps is not None:
        seek = ["-copyts", "-start_at_zero", "-noaccurate_seek", "-ss", f"{max(0, t - 1 / fps):.6f}"]
        vf += f",settb=1/1000000,trim=start_pts={round(round(t * fps) / fps * 1e6)},setpts=PTS-STARTPTS"
    r = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", *seek, "-i", str(cesta),
                        "-frames:v", "1", "-vf", (vf + "," if vf else "") + "scale=160:90,format=gray",
                        "-f", "rawvideo", "-"], capture_output=True)
    if len(r.stdout) != 160 * 90:
        return None
    return np.frombuffer(r.stdout, dtype=np.uint8).astype(np.float32)


def shoda_obrazu(a, b):
    if a is None or b is None or a.std() == 0 or b.std() == 0:
        return None
    return round(float(np.corrcoef(a, b)[0, 1]), 2)


def ffprobe(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(p)],
                       capture_output=True, text=True)
    return json.loads(r.stdout)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dilna", type=Path)
    ap.add_argument("--strih", default="strih.json")
    ap.add_argument("--video", type=Path, help="výchozí: vystup/<nazev>_vNN_navrh.mp4")
    ap.add_argument("--argon", action="store_true")
    a = ap.parse_args()
    dilna = a.dilna.resolve()
    strih = json.loads((dilna / a.strih).read_text(encoding="utf-8"))
    material = json.loads((dilna / "material.json").read_text(encoding="utf-8"))
    sync = json.loads((dilna / "sync.json").read_text(encoding="utf-8"))
    verze = int(strih.get("verze", 1))
    video = a.video or dilna / "vystup" / f"{strih.get('nazev', 'strih')}_v{verze:02d}_navrh.mp4"
    fps = float(strih.get("format", {}).get("fps", 25))
    radky = [f"# Kontrola {video.name}", ""]
    problemy = 0

    info = ffprobe(video)
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    vw, vh = int(v["width"]), int(v["height"])
    au = next((s for s in info["streams"] if s["codec_type"] == "audio"), {})
    radky.append(f"- Formát: {v['width']}×{v['height']}, {v['avg_frame_rate']} fps, {v['codec_name']}, "
                 f"zvuk {au.get('codec_name')} {au.get('sample_rate')} Hz {au.get('channels')} kan., "
                 f"délka {float(info['format']['duration']):.2f} s")
    r = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-i", str(video), "-af", "ebur128=peak=true",
                        "-vf", "blackdetect=d=0.3:pix_th=0.08,freezedetect=n=0.003:d=1.5", "-f", "null", "-"],
                       capture_output=True, text=True)
    err = r.stderr
    m_i = re.findall(r"I:\s+(-?[\d.]+) LUFS", err)
    m_tp = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", err)
    lufs = float(m_i[-1]) if m_i else None
    tp = float(m_tp[-1]) if m_tp else None
    ok_hl = lufs is not None and abs(lufs + 14) <= 1 and tp is not None and tp <= -0.9
    problemy += 0 if ok_hl else 1
    radky.append(f"- Hlasitost: {lufs} LUFS, true peak {tp} dBTP {'OK' if ok_hl else 'MIMO (cíl −14 LUFS, špička pod −1)'}")
    cerne = re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", err)
    zamrzle = re.findall(r"freeze_start: ([\d.]+)", err)
    radky.append(f"- Černé úseky: {', '.join(f'{float(x):.1f}–{float(y):.1f} s' for x, y in cerne) or 'žádné'}")
    radky.append(f"- Zamrzlý obraz: {', '.join(f'{float(x):.1f} s' for x in zamrzle) or 'žádný'}")
    problemy += len(cerne) + len(zamrzle)

    osa = Osa(strih["zvuk"], sync, material)
    klipy, _ = rozpis(strih, osa, fps)
    osa._klipy = klipy
    from fractions import Fraction
    n = klipy[-1]["f1"]
    trvani = n / fps
    try:
        format_ok = (int(v["nb_frames"]) == n and
                     abs(float(Fraction(v["avg_frame_rate"])) / fps - 1) <= 0.001 and
                     abs(float(v["duration"]) - trvani) <= 1 / fps and
                     abs(float(au["duration"]) - osa.trvani) <= 1 / fps + 1024 / 48000)
    except (KeyError, ValueError, ZeroDivisionError):
        format_ok = False
    if not format_ok:
        problemy += 1
        radky.append(f"- Čas obrazu/zvuku nelze potvrdit: plán {n} snímků při {fps} fps, "
                     f"ve videu {v.get('nb_frames', '?')}, zvuk {au.get('duration', '?')} s.")
    with tempfile.TemporaryDirectory() as tmpd:
        vystup_wav = Path(tmpd) / "vystup.wav"
        subprocess.run(["ffmpeg", "-nostdin", "-y", "-loglevel", "error", "-i", str(video), "-vn", "-ac", "1",
                        "-ar", str(SR), str(vystup_wav)], check=True)
        radky += ["", "## Synchron střihů (zvuk kamery proti zvuku výsledného videa)", "",
                  "| č. | kamera | ve videu | posun zvuku | korelace | shoda obrazu | výsledek |", "|---|---|---|---|---|---|---|"]
        for k in klipy:
            if "volne" in k["strih"]:
                continue
            z, src, t_ref = zdroj_klipu(k, osa, fps)
            if not z.get("wav"):
                continue
            t0, t1 = k["f0"] / fps, k["f1"] / fps
            u = osa.useky[k["usek"]]
            nasl = osa.useky[k["usek"] + 1]["start"] if k["usek"] + 1 < len(osa.useky) else osa.trvani
            ciste_od, ciste_do = u["start"] + u["prolnuti"], nasl  # bez prolnutí se sousedním úsekem
            okno = max(t1 - t0, 4.0)
            stred = (t0 + t1) / 2
            o0 = min(max(stred - okno / 2, ciste_od), max(ciste_od, ciste_do - okno))
            o1 = min(o0 + okno, ciste_do)
            zpozd = sync["soubory"][z["id"]].get("zpozdeni_obrazu_ms", 0) / 1000.0
            src_o0 = osa.cas_souboru(z["id"], osa.ref_cas(o0, k["usek"])) + zpozd
            ms, kor = posun_ms(dilna / z["wav"], src_o0, vystup_wav, o0, o1 - o0)
            if ms is None:
                vysl = "nelze změřit"
            elif kor < 0.2:
                vysl = "zvuk nelze potvrdit (ticho, hluk), rozhoduje obraz"
            elif abs(ms) <= 1000 / fps:
                vysl = "OK"
            else:
                vysl = "MIMO"
                problemy += 1
            # obraz: prostřední snímek výsledku proti snímku kamery tam, odkud ho render brát měl
            tm = (t0 + t1) / 2
            prvni = next(kk for kk in klipy if kk["n"] == k["n"])
            t0_strihu = zdroj_klipu(prvni, osa, fps)[1]
            dur_strihu = sum((kk["f1"] - kk["f0"]) / fps for kk in klipy if kk["n"] == k["n"])
            vf = filtr_obrazu(z, k["strih"], vw, vh, fps, strih.get("barvy", {}), t0_strihu, dur_strihu)
            vystup_sn = snimek(video, tm, "")
            if ma_pohyb(k["strih"]):  # pohyblivý výřez: stejný model kamery jako render
                import cv2
                shody = []
                for d in (-1, 0, 1):
                    u = (src - t0_strihu + (tm - t0) + d / fps) / max(dur_strihu, 1e-6)
                    img = snimek_kamery(z, k["strih"], src + (tm - t0) + d / fps, u, vw, vh, fps)
                    sed = None if img is None else cv2.cvtColor(cv2.resize(img, (160, 90)), cv2.COLOR_BGR2GRAY).astype(np.float32).ravel()
                    shody.append(shoda_obrazu(vystup_sn, sed))
            else:
                shody = [shoda_obrazu(vystup_sn, snimek(z["cesta"], src + (tm - t0) + d / fps, vf, fps)) for d in (-1, 0, 1)]
            shody = [x for x in shody if x is not None]
            shoda = max(shody) if shody else None  # ±1 snímek kvůli převodu fps a rychlému pohybu
            titulek = any(float(x["od"]) <= tm <= float(x["do"]) for x in strih.get("titulky", []))
            if shoda is not None and shoda < (0.6 if titulek else 0.8):
                vysl = "OBRAZ NESEDÍ (render vzal jiné místo)" if not titulek else vysl + "; obraz pod titulkem ověřit okem"
                problemy += 0 if titulek else 1
            radky.append(f"| {k['n']} | {z['id']} | {cas(t0)} | {ms} ms | {kor} | {shoda} | {vysl} |")

    # dva podobné záběry za sebou (stejná velikost záběru podle logu Argonu) = vypadá jako chyba
    def zaber_v_case(soubor, t_src):
        lg = dilna / "analyza" / f"log_{soubor}.json"
        if not lg.exists():
            return None, None
        for u in json.loads(lg.read_text(encoding="utf-8"))["useky"]:
            if u.get("od", 0) <= t_src < u.get("do", 0):
                kdo = (u.get("kdo") or "").lower().replace(",", " ").split()
                return u.get("zaber"), (kdo[0] if kdo else None)
        return None, None
    podobne, vady, predchozi = [], [], None
    for k in klipy:
        if predchozi and predchozi["n"] == k["n"]:
            continue
        z, src, _ = zdroj_klipu(k, osa, fps)
        dur = (k["f1"] - k["f0"]) / fps
        typ, kdo = zaber_v_case(z["id"], src + dur / 2)
        if predchozi and typ and typ == predchozi["typ"] and typ != "jine" and kdo and kdo == predchozi["kdo"]:
            podobne.append(f"{predchozi['n']}|{k['n']} ({typ}, {kdo}, {cas(k['f0'] / fps)})")
        predchozi = {"n": k["n"], "typ": typ, "kdo": kdo}
        ob = dilna / "analyza" / f"obraz_{z['id']}.json"  # technické vady záběru z analyza_obrazu.py
        if ob.exists():
            sek = {r["t"]: r["vlajky"] for r in json.loads(ob.read_text(encoding="utf-8"))["sekundy"]}
            vteriny = range(int(src), int(src + dur) + 1)
            for vada in ("neostre", "tma", "prepal"):
                podil = sum(1 for s in vteriny if vada in sek.get(s, [])) / max(1, len(vteriny))
                if podil >= 0.4:
                    vady.append(f"{k['n']} {vada} {podil:.0%} ({cas(k['f0'] / fps)})")
    radky.append("- Dva podobné záběry za sebou (stejný člověk i velikost): " + (", ".join(podobne) if podobne else "žádné"))
    radky.append("- Technické vady záběru (neostré, tma, přepal ≥ 40 % střihu): " + (", ".join(vady) if vady else "žádné"))

    # useknuté hlavy: postava u horního okraje snímku
    # výsledku, 2 snímky za sekundu, YOLO; hlásí střihy, kde se to stane aspoň dvakrát
    try:
        import cv2
        from ultralytics import YOLO
        model = Path.home() / ".local/share/opencv-modely/yolo11n.pt"  # stejný model jako svisle.py
        detektor = YOLO(str(model) if model.exists() else "yolo11n.pt")
        cap = cv2.VideoCapture(str(video))
        hlavy = {}
        for k in klipy:
            for f in range(k["f0"], k["f1"], max(1, int(fps / 2))):
                cap.set(cv2.CAP_PROP_POS_FRAMES, f)
                ok, img = cap.read()
                if not ok:
                    continue
                vys, sir = img.shape[:2]
                for x0, y0, x1, y1 in detektor(img, verbose=False, classes=[0], conf=0.45)[0].boxes.xyxy.tolist():
                    if y0 < 0.012 * vys and y1 - y0 > 0.35 * vys and x1 - x0 > 0.06 * sir:
                        hlavy[k["n"]] = hlavy.get(k["n"], 0) + 1
                        break
        cap.release()
        usek = [f"{n} ({cas(next(k['f0'] for k in klipy if k['n'] == n) / fps)}, {c}×)" for n, c in sorted(hlavy.items()) if c >= 2]
        if usek:
            problemy += 1
        radky.append("- Useknuté hlavy (postava u horního okraje): " + (", ".join(usek) if usek else "žádné"))
    except ImportError:
        radky.append("- Useknuté hlavy: nekontrolováno (chybí ultralytics nebo opencv ve venv strih)")

    if a.argon:
        with tempfile.TemporaryDirectory(dir=dilna) as tmp:
            maly = Path(tmp) / "navrh.mp4"
            subprocess.run(["ffmpeg", "-nostdin", "-y", "-loglevel", "error", "-i", str(video), "-vf", "scale=-2:480",
                            "-c:v", "libx264", "-preset", "veryfast", "-crf", "28", "-c:a", "aac", "-b:a", "96k",
                            str(maly)], check=True)
            prompt = ("Soubor navrh.mp4 je návrh prezentačního sestřihu z koncertu. Podívej se na celé video se zvukem "
                      "a nic jiného nečti, nespouštěj ani nezapisuj. Jako zkušený střihač vypiš česky body s časem "
                      "(m:ss), co by vadilo divákovi: obraz nesedí na zvuk (ústa, ruce na nástroji), rozmazaný nebo "
                      "roztřesený záběr, dva podobné záběry za sebou, střih uprostřed pohybu, moc krátký nebo moc dlouhý "
                      "záběr, skok v hudbě, useknutý konec. Na konec 3 nejsilnější místa. Nic si nevymýšlej; když si "
                      "nejsi jistý, napiš to.")
            prechody = [cas(u["start"] + u["prolnuti"] / 2) for u in osa.useky[1:]]
            if prechody:
                prompt += (" Ve zvuku jsou záměrné skoky v písni (část se vynechává) v časech " + ", ".join(prechody) +
                           ". U každého z nich zvlášť napiš, jestli je skok v hudbě slyšet (rytmus, harmonie, zpěv "
                           "uprostřed slova) a jestli obraz v tu chvíli nepůsobí jako chyba.")
            # POZOR: posílá návrh videa ze záznamu externí službě (AGY/Google) a běží bez potvrzování; pouštět jen nad vlastním materiálem.
            r = subprocess.run(["agy", "--model", "gemini-4-argon", "--effort", "medium", "--dangerously-skip-permissions",
                                "--add-dir", tmp, "-p", prompt, "--output-format", "json", "--print-timeout", "900s"],
                               capture_output=True, text=True, cwd=tmp, timeout=1000)
            try:
                odpoved = json.loads(r.stdout).get("response", "")
            except json.JSONDecodeError:
                odpoved = f"AGY selhal: {r.stdout[-300:]} {r.stderr[-300:]}"
        radky += ["", "## Argon zhlédl návrh (názor modelu, ověřit okem)", "", odpoved.strip()]

    radky.insert(2, f"**Automatické kontroly: {'bez nálezu' if problemy == 0 else f'{problemy} nálezů'}**\n")
    cil = dilna / "vystup" / f"{strih.get('nazev', 'strih')}_kontrola_v{verze:02d}.md"
    cil.write_text("\n".join(radky) + "\n", encoding="utf-8")
    print("\n".join(radky[:14]))
    print(f"… celé: {cil}")


if __name__ == "__main__":
    main()
