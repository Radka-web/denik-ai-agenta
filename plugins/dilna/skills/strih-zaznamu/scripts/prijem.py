#!/usr/bin/env python3
"""Příjem materiálu: soupis souborů, proxy pro analýzu a WAV pro synchronizaci.

Originály jen čte, nic v nich nemění. Do dílny zapíše:
  material.json   soupis (kamera, délka, fps, rozlišení, prokládání, zvuk, timecode)
  proxy/<id>.mp4  640x360, H.264, zvuk mono (pro AGY/Argon a rychlé náhledy)
  wav/<id>.wav    mono 22 050 Hz (synchronizace, analýza zvuku)

Použití:
  prijem.py <slozka_originalu> <dilna> [--master SOUBOR] [--paralelne 2] [--bez-proxy]

ID souboru = <podsložka>_<jméno> (podsložka = kamera, např. kamera2_C0004).
--master: zvuk z pultu (cesta k souboru uvnitř složky originálů nebo kdekoli jinde).
"""
import argparse
import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

VIDEO = {".mp4", ".mov", ".mxf", ".mts", ".m2ts", ".avi", ".mkv", ".m4v", ".mpg", ".mpeg", ".webm"}
ZVUK = {".wav", ".mp3", ".flac", ".aif", ".aiff", ".m4a", ".bwf", ".ogg", ".opus", ".wma"}
NEDEKODOVATELNE = {".braw", ".r3d", ".ari", ".crm"}  # převést v Resolve na ProRes/DNxHR


def sanitizuj(text: str) -> str:
    text = re.sub(r"[^\w\-]+", "_", text, flags=re.UNICODE).strip("_")
    return text or "x"


def ffprobe(cesta: Path) -> dict:
    vystup = subprocess.run(
        ["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(cesta)],
        capture_output=True, text=True)
    if vystup.returncode != 0:
        raise RuntimeError(vystup.stderr.strip()[:300])
    return json.loads(vystup.stdout)


def zlomek(text: str) -> float:
    if not text or text in ("0/0", "N/A"):
        return 0.0
    if "/" in text:
        a, b = text.split("/")
        return float(a) / float(b) if float(b) else 0.0
    return float(text)


def popis(cesta: Path, koren: Path) -> dict:
    info = ffprobe(cesta)
    fmt = info.get("format", {})
    tagy = {k.lower(): v for k, v in (fmt.get("tags") or {}).items()}
    video = [s for s in info["streams"] if s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic")]
    zvuky = [s for s in info["streams"] if s.get("codec_type") == "audio"]
    rel = cesta.relative_to(koren) if koren in cesta.parents else Path(cesta.name)
    kamera = sanitizuj(rel.parts[0]) if len(rel.parts) > 1 else "hlavni"
    zaznam = {
        "id": sanitizuj(f"{kamera}_{cesta.stem}") if kamera != "hlavni" else sanitizuj(cesta.stem),
        "kamera": kamera,
        "cesta": str(cesta),
        "typ": "video" if video else "zvuk",
        "trvani": round(float(fmt.get("duration") or 0), 3),
        "velikost_mb": round(cesta.stat().st_size / 1e6, 1),
        "creation_time": tagy.get("creation_time"),
        "timecode": tagy.get("timecode"),
        "zvuk_stop": len(zvuky),
    }
    if video:
        v = video[0]
        stags = {k.lower(): val for k, val in (v.get("tags") or {}).items()}
        zaznam.update({
            "kodek": v.get("codec_name"),
            "w": v.get("width"), "h": v.get("height"),
            "fps": round(zlomek(v.get("avg_frame_rate") or v.get("r_frame_rate")), 3),
            "prokladane": v.get("field_order") not in (None, "progressive", "unknown"),
            "pix_fmt": v.get("pix_fmt"),
            "barvy": "/".join(str(v.get(k)) for k in ("color_primaries", "color_transfer", "color_space") if v.get(k)),
            "rotace": stags.get("rotate"),
        })
        if not zaznam["timecode"]:
            zaznam["timecode"] = stags.get("timecode")
        # délka obrazu, ne kontejneru: obraz bývá kratší než zvuk (review Astry, nález 5)
        try:
            delka_obrazu = float(v.get("duration") or 0)
        except ValueError:
            delka_obrazu = 0.0
        if 0 < delka_obrazu < zaznam["trvani"] - 0.05:
            zaznam["trvani_kontejner"] = zaznam["trvani"]
            zaznam["trvani"] = round(delka_obrazu, 3)
    if zvuky:
        a = zvuky[0]
        zaznam.update({"zvuk_hz": int(a.get("sample_rate") or 0), "zvuk_kanaly": a.get("channels")})
    return zaznam


def spust(prikaz: list) -> None:
    r = subprocess.run(prikaz, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(" ".join(prikaz[:6]) + " … " + r.stderr.strip()[-400:])


def udelej_proxy(z: dict, dilna: Path) -> None:
    proxy = dilna / "proxy" / f"{z['id']}.mp4"
    if proxy.exists() and proxy.stat().st_size > 0:
        return
    filtry = []
    if z.get("prokladane"):
        filtry.append("bwdif=mode=send_frame")
    filtry.append("scale=-2:360:flags=bicubic")
    if (z.get("fps") or 25) > 30:
        filtry.append("fps=25")
    prikaz = ["ffmpeg", "-nostdin", "-y", "-loglevel", "error", "-i", z["cesta"], "-map", "0:v:0",
              "-map", "0:a:0?", "-vf", ",".join(filtry), "-c:v", "libx264", "-preset", "veryfast",
              "-crf", "30", "-g", "50", "-c:a", "aac", "-b:a", "96k", "-ac", "1", "-ar", "48000",
              "-movflags", "+faststart", str(proxy) + ".tmp.mp4"]
    spust(prikaz)
    (Path(str(proxy) + ".tmp.mp4")).rename(proxy)


def udelej_wav(z: dict, dilna: Path) -> None:
    wav = dilna / "wav" / f"{z['id']}.wav"
    if wav.exists() and wav.stat().st_size > 0:
        return
    spust(["ffmpeg", "-nostdin", "-y", "-loglevel", "error", "-i", z["cesta"], "-map", "0:a:0",
           "-af", "aresample=22050:async=1:first_pts=0", "-ac", "1", "-ar", "22050", "-c:a", "pcm_s16le", str(wav)])


def plocha_obrazu(proxy: Path, delka: float):
    """Skutečná plocha obrazu bez černých pruhů (cropdetect ve třech místech náhledu), normovaně [x0,y0,x1,y1];
    None, když obraz vyplňuje celý rám. 20. 11. 2026: mobil 1080×1080 uprostřed rámu 1920×1080."""
    import re as _re
    nalez = []
    for podil in (0.2, 0.5, 0.8):
        r = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-ss", f"{delka * podil:.1f}", "-i", str(proxy), "-t", "3",
                            "-vf", "cropdetect=24:2:0", "-f", "null", "-"], capture_output=True, text=True)
        m = _re.findall(r"crop=(\d+):(\d+):(\d+):(\d+)", r.stderr)
        if m:
            nalez.append(tuple(int(x) for x in m[-1]))
    if not nalez:
        return None
    cw, ch, cx, cy = max(set(nalez), key=nalez.count)
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                        "-of", "csv=p=0", str(proxy)], capture_output=True, text=True)
    pw, ph = (int(x) for x in r.stdout.strip().split(","))
    if cw * ch >= 0.95 * pw * ph:
        return None
    return [round(cx / pw, 4), round(cy / ph, 4), round((cx + cw) / pw, 4), round((cy + ch) / ph, 4)]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("originaly", type=Path)
    ap.add_argument("dilna", type=Path)
    ap.add_argument("--master", type=Path, help="zvuk z pultu")
    ap.add_argument("--paralelne", type=int, default=2)
    ap.add_argument("--bez-proxy", action="store_true")
    ap.add_argument("--puvodni", type=Path, help="složka originálů na ploše, když <originaly> je jejich kopie v dílně "
                    "(timeline pro Resolve pak odkazuje na originály)")
    a = ap.parse_args()

    koren = a.originaly.resolve()
    dilna = a.dilna.resolve()
    for d in ("proxy", "wav"):
        (dilna / d).mkdir(parents=True, exist_ok=True)

    soubory, preskoceno = [], []
    for p in sorted(koren.rglob("*")):
        if not p.is_file() or p.name.startswith("._"):
            continue
        pripona = p.suffix.lower()
        if pripona in NEDEKODOVATELNE:
            preskoceno.append({"cesta": str(p), "duvod": "RAW formát kamery, ffmpeg ho neotevře: převést v Resolve na ProRes nebo DNxHR"})
        elif pripona in VIDEO | ZVUK:
            soubory.append(p)
    if a.master and a.master.resolve() not in soubory:
        soubory.append(a.master.resolve())

    zaznamy, ids = [], set()
    predchozi = dilna / "material.json"
    katalog = json.loads(predchozi.read_text(encoding="utf-8")) if predchozi.exists() else {}
    podle_cesty = dict(katalog.get("pridelena_id", {}))
    podle_cesty.update({z["cesta"]: z["id"] for z in katalog.get("soubory", [])})
    rezervovane = set(podle_cesty.values())
    for p in soubory:
        try:
            z = popis(p, koren)
        except Exception as e:  # noqa: BLE001
            preskoceno.append({"cesta": str(p), "duvod": f"ffprobe: {e}"})
            continue
        if z["zvuk_stop"] == 0 and z["typ"] == "zvuk":
            preskoceno.append({"cesta": str(p), "duvod": "bez zvukové stopy"})
            continue
        zaklad, n = z["id"], 2
        if str(p) in podle_cesty:
            z["id"] = podle_cesty[str(p)]
        else:
            while z["id"] in ids or z["id"] in rezervovane:
                z["id"] = f"{zaklad}_{n}"
                n += 1
        podle_cesty[str(p)] = z["id"]
        ids.add(z["id"])
        z["proxy"] = f"proxy/{z['id']}.mp4" if z["typ"] == "video" else None
        z["wav"] = f"wav/{z['id']}.wav" if z["zvuk_stop"] else None
        z["master"] = bool(a.master and p == a.master.resolve())
        if a.puvodni and koren in p.parents:
            z["cesta_original"] = str(a.puvodni / p.relative_to(koren))
        zaznamy.append(z)

    def delka(cesta: Path) -> float:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(cesta)],
                           capture_output=True, text=True)
        try:
            return float(r.stdout.strip())
        except ValueError:
            return 0.0

    def s_kontrolou(vyrob, cesta: Path, z: dict, co: str) -> None:
        """Výpadek čtení z disku Windows ffmpeg bere jako konec souboru a skončí „úspěšně“ se zkráceným výstupem
        (20. 11. 2026: náhledy 46 min místo 62). Proto délku ověřit a při zkrácení převod zopakovat."""
        d = 0.0
        for pokus in range(3):
            vyrob(z, dilna)
            d = delka(cesta)
            if d >= z["trvani"] - 1.0:
                return
            print(f"ZKRÁCENO {co} {z['id']}: {d:.1f} s místo {z['trvani']:.1f} s, pokus {pokus + 2}", flush=True)
            cesta.unlink(missing_ok=True)
        raise RuntimeError(f"{co} zůstává zkrácený ({d:.1f} z {z['trvani']:.1f} s): zkopírovat originál na disk WSL a zkusit znovu")

    def zpracuj(z: dict) -> str:
        try:
            if z["wav"]:
                s_kontrolou(udelej_wav, dilna / z["wav"], z, "zvuk")
            if z["proxy"] and not a.bez_proxy:
                s_kontrolou(udelej_proxy, dilna / z["proxy"], z, "náhled")
                ob = plocha_obrazu(dilna / z["proxy"], z["trvani"])
                if ob:
                    z["obsah"] = ob
                    return f"ok   {z['id']} (obraz jen v ploše {ob}, zbytek černé pruhy)"
            return f"ok   {z['id']}"
        except Exception as e:  # noqa: BLE001
            z["chyba"] = str(e)
            return f"CHYBA {z['id']}: {e}"

    with ThreadPoolExecutor(max_workers=max(1, a.paralelne)) as ex:
        for radek in ex.map(zpracuj, zaznamy):
            print(radek, flush=True)

    vystup = {
        "vytvoreno": datetime.now().isoformat(timespec="seconds"),
        "originaly": str(koren),
        "master": next((z["id"] for z in zaznamy if z["master"]), None),
        "soubory": zaznamy,
        "pridelena_id": podle_cesty,
        "preskoceno": preskoceno,
    }
    (dilna / "material.json").write_text(json.dumps(vystup, ensure_ascii=False, indent=1), encoding="utf-8")

    celkem = sum(z["trvani"] for z in zaznamy if z["typ"] == "video")
    kamery = sorted({z["kamera"] for z in zaznamy if z["typ"] == "video"})
    print(f"\n{len(zaznamy)} souborů, video celkem {celkem/60:.1f} min, kamery: {', '.join(kamery)}")
    fps = sorted({z.get("fps") for z in zaznamy if z["typ"] == "video"})
    if len(fps) > 1:
        print(f"POZOR: různé snímkové frekvence {fps}")
    if any(z.get("prokladane") for z in zaznamy):
        print("POZOR: prokládané video, render ho odprokládá (bwdif)")
    for p in preskoceno:
        print(f"PŘESKOČENO {p['cesta']}: {p['duvod']}")
    if not vystup["master"]:
        print("Zvuk z pultu nezadán: synchronizace vezme jako vztažný nejdelší soubor se zvukem.")


if __name__ == "__main__":
    sys.exit(main())
