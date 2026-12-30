"""Jeden videoklip z Gemini Omni Flash (Interactions API): výchozí obrázek + prompt -> mp4.
Klíč z proměnné prostředí GEMINI_API_KEY jen v hlavičce x-goog-api-key (nikdy do URL, logu ani výpisu).
Žádné opakování při chybě (dvojí platba); útrata do gemini_utrata.jsonl v aktuální složce (jiná cesta: proměnná GEMINI_UTRATA).
Použití: python omni_klip.py obrazek.jpg prompt.txt vystup.mp4 "účel do deníku" [--res 720p] [--pomer 9:16] [--konec posledni.jpg] [--model gemini-omni-1.2-flash]
(--model: výchozí gemini-omni-1.1-flash; verze 1.2 je levnější, 12 USD/M tokenů videa, umí až 15 s a má vlastní denní limit požadavků: na Tier 1
40 denně proti 20 u verze 1.1; limity jsou na projekt a model, obnova o půlnoci pacifického času; aistudio.google.com/docs/rate-limits a /docs/pricing, stav 13. 11. 2026)
(--konec = poslední snímek: interpolace první -> poslední, dva obrázky v input za sebou, docs „First and last frame“)"""
import os
import sys
import json
import time
import base64
import pathlib
import datetime
import subprocess
import urllib.request
import urllib.error

API = "https://generativelanguage.googleapis.com/v1beta"
MODEL = "gemini-omni-1.1-flash"
DENIK = pathlib.Path(os.environ.get("GEMINI_UTRATA", "gemini_utrata.jsonl"))
# ai.google.dev/gemini-api/docs/pricing (stav 19. 10. 2026): vstup 1,50 USD/M tokenů, video výstup 17,50 USD/M,
# 5 792 tokenů na sekundu 720p
CENA_VSTUP, CENA_VIDEO, TOKENY_720P_S = 1.50, 17.50, 5792
CENA_VIDEO_MODELU = {"gemini-omni-1.1-flash": 17.50, "gemini-omni-1.2-flash": 12.00}   # USD za milion tokenů videa na výstupu


def klic():
    hodnota = os.environ.get("GEMINI_API_KEY", "").strip()
    if not hodnota:
        raise SystemExit("chybí proměnná prostředí GEMINI_API_KEY")
    return hodnota


def volani(metoda, url, telo=None, timeout=900, surove=False):
    req = urllib.request.Request(url, method=metoda, data=None if telo is None else json.dumps(telo).encode(),
                                 headers={"Content-Type": "application/json", "x-goog-api-key": klic()})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = r.read()
            return data if surove else json.loads(data)
    except urllib.error.HTTPError as e:
        raise SystemExit(f"HTTP {e.code}: {e.read().decode(errors='ignore')[:600]}") from None


def main():
    obrazek, prompt_soubor, vystup, ucel = sys.argv[1:5]
    res = sys.argv[sys.argv.index("--res") + 1] if "--res" in sys.argv else "720p"
    pomer = sys.argv[sys.argv.index("--pomer") + 1] if "--pomer" in sys.argv else "16:9"
    model = sys.argv[sys.argv.index("--model") + 1] if "--model" in sys.argv else MODEL
    cena_videa = CENA_VIDEO_MODELU.get(model, CENA_VIDEO)
    prompt = pathlib.Path(prompt_soubor).read_text(encoding="utf-8").strip()
    obrazky = [obrazek] + ([sys.argv[sys.argv.index("--konec") + 1]] if "--konec" in sys.argv else [])
    vstup = [{"type": "image", "data": base64.b64encode(pathlib.Path(o).read_bytes()).decode(), "mime_type": "image/jpeg"}
             for o in obrazky]
    telo = {"model": model,
            "input": vstup + [{"type": "text", "text": prompt}],
            "response_format": {"type": "video", "resolution": res, "aspect_ratio": pomer, "delivery": "uri"},
            "background": False, "stream": False}
    t0 = time.time()
    print(f"{datetime.datetime.now():%H:%M:%S} odesílám (model {model}, {res}, horní mez ceny za 10 s ~{10 * TOKENY_720P_S * cena_videa / 1e6 + 0.01:.2f} USD)…", flush=True)
    odp = volani("POST", f"{API}/interactions", telo)
    print(f"odpověď za {time.time() - t0:.0f} s, stav: {odp.get('status')}", flush=True)
    pathlib.Path(vystup + ".odpoved.json").write_text(json.dumps({k: v for k, v in odp.items() if k != 'steps'}, ensure_ascii=False, indent=1))
    video = None
    for krok in odp.get("steps", []):
        if krok.get("type") == "model_output":
            for c in krok.get("content", []):
                if c.get("type") == "video":
                    video = c
        if krok.get("type") == "thought":
            for c in krok.get("content", []):
                print("myšlenka modelu:", (c.get("text") or "")[:400])
    if video is None:
        raise SystemExit("ve odpovědi není video: " + json.dumps(odp, ensure_ascii=False)[:800])
    if video.get("data"):
        pathlib.Path(vystup).write_bytes(base64.b64decode(video["data"]))
    else:
        file_id = video["uri"].split("files/")[-1].split(":")[0]
        while True:
            stav = volani("GET", f"{API}/files/{file_id}", timeout=60)
            if stav.get("state") == "ACTIVE":
                break
            if stav.get("state") == "FAILED":
                raise SystemExit("generování selhalo: " + json.dumps(stav)[:400])
            time.sleep(5)
        pathlib.Path(vystup).write_bytes(volani("GET", f"{API}/files/{file_id}:download?alt=media", timeout=300, surove=True))
    delka = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", vystup],
                                 capture_output=True, text=True).stdout.strip() or 10)
    usage = odp.get("usage") or {}
    vstup_tok = usage.get("total_input_tokens") or usage.get("input_tokens") or 2000
    usd = round(vstup_tok * CENA_VSTUP / 1e6 + min(delka, 15.0) * TOKENY_720P_S * cena_videa / 1e6, 4)
    with open(DENIK, "a") as f:
        f.write(json.dumps({"cas": datetime.datetime.now().isoformat(timespec="seconds"), "model": model, "ucel": ucel,
                            "usd": usd, "usage": usage, "delka_s": round(delka, 2)}, ensure_ascii=False) + "\n")
    print(f"hotovo za {time.time() - t0:.0f} s: {vystup} ({delka:.2f} s), účtováno odhadem {usd:.2f} USD, usage: {json.dumps(usage)[:300]}")


if __name__ == "__main__":
    main()
