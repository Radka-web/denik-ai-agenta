#!/usr/bin/env python3
"""Obsahový log záběrů: Gemini 4 Argon přes AGY (předplatné, ne API) zhlédne proxy se zvukem
a vrátí časované úseky: typ záběru, kdo, co se děje, pohyb kamery, kvalita, síla momentu 1–5.

Argon časy střihů trefuje asi na ±0,5 s (ověřeno 20. 11. 2026), přesný snímek vybírá render
a analýza obrazu. Dlouhé soubory dělí na kusy (výchozí 8 min), běží 2 naráz.

Výstupy: dilna/analyza/log_<id>.json (časy v souboru i v referenci), dilna/analyza/log.md (přehled)
Použití: log_argon.py <dilna> [--jen ID ...] [--kus-s 480] [--effort medium] [--popis "koncert, koncertní sál"]
"""
import argparse
import json
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ZADANI = """Jsi asistent střihače. Soubor {soubor} je úsek záznamu jedné kamery ({kamera}) z akce: {popis}.
Podívej se na celé video i se zvukem (otevři ho nástrojem pro čtení souborů jako video).
Nic neinstaluj, nic nespouštěj, žádné jiné soubory nečti a nic nezapisuj.

Vrať POUZE JSON pole (bez dalšího textu). Každý prvek je jeden úsek bez střihu ve smyslu obsahu:
{{"od": s, "do": s, "zaber": "celek|polocelek|detail|velky_detail|publikum|exterier|jine",
  "kdo": "kdo nebo co je hlavně v obraze", "deje_se": "krátce, česky",
  "kamera": "staticky|svenk|zoom|rucni|jizda", "kvalita": "ok|neostre|roztresene|tma|prepal|zakryte",
  "sila": 1-5, "pozn": "nepovinné: silný detail, reakce publika, potlesk, věta z pódia…"}}
Časy jsou sekundy od začátku tohoto souboru s jedním desetinným místem. Úseky na sebe navazují
a pokrývají celý soubor; jeden úsek je 2 až 20 sekund. "sila" = jak dobrý je moment do čtyřminutového
prezentačního videa ve srovnání se zbytkem tohoto souboru: běžný použitelný úsek = 3, 4 = výrazně nad průměrem,
5 = jen výjimečné vrcholy (nejvýš asi každý desátý úsek: emoce, silné gesto, krásné světlo, publikum v extázi),
2 = slabé (tvář zakrytá, nic se neděje, kamera hledá kompozici), 1 = nepoužitelné (klapka, tma, mimo ostrost).
"""


def ffprobe_delka(p: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                       capture_output=True, text=True)
    return float(r.stdout.strip() or 0)


def vyrez(proxy: Path, od: float, delka: float, cil: Path) -> None:
    subprocess.run(["ffmpeg", "-nostdin", "-y", "-loglevel", "error", "-ss", f"{od:.3f}", "-i", str(proxy),
                    "-t", f"{delka:.3f}", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "30",
                    "-c:a", "aac", "-b:a", "64k", str(cil)], check=True)


def zavolej_argon(slozka: Path, soubor: str, kamera: str, popis: str, effort: str, timeout: int):
    prompt = ZADANI.format(soubor=soubor, kamera=kamera, popis=popis)
    # POZOR: posílá snímky a zvuk ze záznamu externí službě (AGY/Google) a běží bez potvrzování; pouštět jen nad vlastním materiálem.
    r = subprocess.run(["agy", "--model", "gemini-4-argon", "--effort", effort, "--dangerously-skip-permissions",
                        "--add-dir", str(slozka), "-p", prompt, "--output-format", "json",
                        "--print-timeout", f"{timeout}s"],
                       capture_output=True, text=True, cwd=slozka, timeout=timeout + 60)
    try:
        d = json.loads(r.stdout)
    except json.JSONDecodeError:
        raise RuntimeError(f"AGY nevrátil JSON: {r.stdout[-300:]} {r.stderr[-300:]}")
    if d.get("status") != "SUCCESS":
        raise RuntimeError(f"AGY status {d.get('status')}: {str(d)[:300]}")
    text = d.get("response", "")
    m = re.search(r"\[.*\]", text, re.S)
    if not m:
        raise RuntimeError(f"v odpovědi není JSON pole: {text[:300]}")
    return json.loads(m.group(0))


def cas(t):
    if t is None:
        return "-"
    m, s = divmod(abs(t), 60)
    return f"{'-' if t < 0 else ''}{int(m)}:{s:04.1f}"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dilna", type=Path)
    ap.add_argument("--jen", nargs="*")
    ap.add_argument("--kus-s", type=float, default=480)
    ap.add_argument("--effort", default="medium", choices=["low", "medium", "high"])
    ap.add_argument("--popis", default="živý koncert")
    ap.add_argument("--paralelne", type=int, default=2)
    a = ap.parse_args()
    dilna = a.dilna.resolve()
    material = json.loads((dilna / "material.json").read_text(encoding="utf-8"))
    sync = {}
    if (dilna / "sync.json").exists():
        sync = json.loads((dilna / "sync.json").read_text(encoding="utf-8"))["soubory"]
    (dilna / "analyza").mkdir(exist_ok=True)

    ulohy = []
    tmp = Path(tempfile.mkdtemp(prefix="argon_", dir=dilna))
    for z in material["soubory"]:
        if z["typ"] != "video" or (a.jen and z["id"] not in a.jen):
            continue
        if (dilna / "analyza" / f"log_{z['id']}.json").exists():
            print(f"mám    {z['id']} (log už existuje, smaž ho pro nový běh)")
            continue
        proxy = dilna / z["proxy"]
        delka = ffprobe_delka(proxy)
        od = 0.0
        while od < delka - 1:
            d = min(a.kus_s, delka - od)
            slozka = tmp / f"{z['id']}_{int(od):05d}"
            slozka.mkdir()
            vyrez(proxy, od, d, slozka / "usek.mp4")
            ulohy.append((z, od, slozka))
            od += d

    def proved(uloha):
        z, od, slozka = uloha
        posledni = None
        for _ in range(2):
            try:
                useky = zavolej_argon(slozka, "usek.mp4", z["kamera"], a.popis, a.effort, 900)
                return z["id"], od, useky, None
            except Exception as e:  # noqa: BLE001
                posledni = str(e)
                if "429" in posledni or "quota" in posledni.lower():
                    break
        return z["id"], od, [], posledni

    vysledky = {}
    with ThreadPoolExecutor(max_workers=a.paralelne) as ex:
        for zid, od, useky, chyba in ex.map(proved, ulohy):
            if chyba:
                print(f"CHYBA  {zid} od {od:.0f} s: {chyba[:200]}")
            else:
                print(f"ok     {zid} od {od:.0f} s: {len(useky)} úseků")
            vysledky.setdefault(zid, []).append((od, useky, chyba))

    for zid, kusy in vysledky.items():
        s = sync.get(zid)
        useky = []
        for od, kus, chyba in sorted(kusy, key=lambda x: x[0]):
            for u in kus:
                try:
                    u0, u1 = float(u["od"]) + od, float(u["do"]) + od
                except (KeyError, TypeError, ValueError):
                    continue
                u["od"], u["do"] = round(u0, 1), round(u1, 1)
                if s and s.get("stav") != "nenalezeno":
                    u["ref_od"] = round(u0 * (1 + s["b"]) + s["a"], 1)
                    u["ref_do"] = round(u1 * (1 + s["b"]) + s["a"], 1)
                useky.append(u)
        chyby = [f"od {od:.0f} s: {c}" for od, _, c in kusy if c]
        (dilna / "analyza" / f"log_{zid}.json").write_text(
            json.dumps({"id": zid, "useky": useky, "chyby": chyby}, ensure_ascii=False, indent=1), encoding="utf-8")

    radky = ["# Log záběrů (Gemini 4 Argon)", ""]
    for p in sorted((dilna / "analyza").glob("log_*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        radky += [f"## {d['id']}", "", "| ref | v souboru | záběr | kdo | děje se | kamera | kvalita | síla | pozn. |",
                  "|---|---|---|---|---|---|---|---|---|"]
        for u in d["useky"]:
            radky.append(f"| {cas(u.get('ref_od'))}–{cas(u.get('ref_do'))} | {cas(u['od'])}–{cas(u['do'])} | "
                         f"{u.get('zaber', '')} | {u.get('kdo', '')} | {u.get('deje_se', '')} | {u.get('kamera', '')} | "
                         f"{u.get('kvalita', '')} | {u.get('sila', '')} | {u.get('pozn', '')} |")
        if d.get("chyby"):
            radky += ["", "Chyby: " + "; ".join(d["chyby"])]
        radky.append("")
    (dilna / "analyza" / "log.md").write_text("\n".join(radky), encoding="utf-8")
    subprocess.run(["rm", "-rf", str(tmp)])
    print(f"Přehled: {dilna / 'analyza' / 'log.md'}")


if __name__ == "__main__":
    sys.exit(main())
