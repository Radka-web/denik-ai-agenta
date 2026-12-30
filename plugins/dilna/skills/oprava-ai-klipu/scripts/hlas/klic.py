import os
def klic(name="ELEVENLABS_API_KEY_2"):
    hodnota = os.environ.get(name, "").strip()
    if not hodnota:
        raise SystemExit(f"chybí proměnná prostředí {name}")
    return hodnota
