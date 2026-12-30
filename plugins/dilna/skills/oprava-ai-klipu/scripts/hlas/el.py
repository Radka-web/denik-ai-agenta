"""ElevenLabs: hlasy, modely, nastavení hlasu a převod hlasu (speech-to-speech).
Klíče se čtou z proměnných prostředí ELEVENLABS_API_KEY a ELEVENLABS_API_KEY_2 a nikam se nevypisují.
Použití:
  python -I el.py hlasy
  python -I el.py modely <ucet>
  python -I el.py nastaveni <ucet> <voice_id>
  python -I el.py prevod <ucet> <voice_id> <vstup.wav> <vystup.pcm> <format> [model_id] [nastaveni.json]
ucet: hlavni | druhy
"""
import json
import os
import sys
import urllib.error
import urllib.request
import uuid

API = "https://api.elevenlabs.io"
UA = "oprava-ai-klipu/1.0"


def klice():
    out = {}
    for jmeno, ucet in (("ELEVENLABS_API_KEY", "hlavni"), ("ELEVENLABS_API_KEY_2", "druhy")):
        hodnota = os.environ.get(jmeno, "").strip()
        if hodnota:
            out[ucet] = hodnota
    return out


def get(klic, cesta):
    req = urllib.request.Request(API + cesta, headers={"xi-api-key": klic, "User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        return {"_chyba": e.code, "_text": e.read().decode("utf-8", "replace")[:300]}


def hlasy():
    for ucet, klic in klice().items():
        data = get(klic, "/v1/voices")
        if "_chyba" in data:
            print(f"[{ucet}] chyba {data['_chyba']}: {data['_text']}")
            continue
        v = data.get("voices", [])
        vlastni = [x for x in v if x.get("category") not in ("premade",)]
        print(f"[{ucet}] hlasů celkem {len(v)}, vlastních/knihovna {len(vlastni)}")
        for x in vlastni:
            print(f"   {x.get('name')!r:40s} {x.get('voice_id')}  {x.get('category')}")


def modely(ucet):
    data = get(klice()[ucet], "/v1/models")
    if isinstance(data, dict):
        print(data)
        return
    for m in data:
        if m.get("can_do_voice_conversion"):
            jazyky = [j.get("language_id") for j in m.get("languages", [])]
            print(f"   {m['model_id']:32s} převod hlasu ANO, čeština {'ANO' if 'cs' in jazyky else 'ne'}, "
                  f"cena x{m.get('model_rates', {}).get('character_cost_multiplier', '?')}")


def nastaveni(ucet, voice_id):
    print(json.dumps(get(klice()[ucet], f"/v1/voices/{voice_id}/settings"), ensure_ascii=False))


def prevod(ucet, voice_id, vstup, vystup, fmt, model="eleven_multilingual_sts_v2", nast="", odstranit_pozadi="false"):
    hranice = uuid.uuid4().hex
    pole = {"model_id": model, "seed": "42", "remove_background_noise": odstranit_pozadi}
    if nast:
        pole["voice_settings"] = open(nast, encoding="utf-8").read().strip()
    telo = b""
    for k, hodnota in pole.items():
        telo += f"--{hranice}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{hodnota}\r\n".encode()
    telo += (f"--{hranice}\r\nContent-Disposition: form-data; name=\"audio\"; filename=\"hlas.wav\"\r\n"
             f"Content-Type: audio/wav\r\n\r\n").encode() + open(vstup, "rb").read() + f"\r\n--{hranice}--\r\n".encode()
    req = urllib.request.Request(
        f"{API}/v1/speech-to-speech/{voice_id}?output_format={fmt}", data=telo, method="POST",
        headers={"xi-api-key": klice()[ucet], "User-Agent": UA,
                 "Content-Type": f"multipart/form-data; boundary={hranice}"})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            obsah = r.read()
            open(vystup, "wb").write(obsah)
            print(f"OK {len(obsah)} B, content-type {r.headers.get('content-type')}")
            for h in ("request-id", "character-cost", "x-character-count", "history-item-id"):
                if r.headers.get(h):
                    print(f"   {h}: {r.headers.get(h)}")
    except urllib.error.HTTPError as e:
        print(f"CHYBA {e.code}: {e.read().decode('utf-8', 'replace')[:500]}")
        sys.exit(1)


if __name__ == "__main__":
    prikaz, *argumenty = sys.argv[1:]
    {"hlasy": hlasy, "modely": modely, "nastaveni": nastaveni, "prevod": prevod}[prikaz](*argumenty)
