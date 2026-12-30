# ElevenLabs TTS klonem: python3 -I tts.py "text" vystup.mp3 voice_id promenna_klice
import os, sys, json, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from klic import klic
text, vystup, vid, kl = sys.argv[1:5]
telo = json.dumps({"text": text, "model_id": "eleven_multilingual_v2", **({"seed": int(os.environ["SEED"])} if os.environ.get("SEED") else {}),
                   "voice_settings": {"stability": 0.5, "similarity_boost": 0.8, "style": 0.0, "use_speaker_boost": True, "speed": float(os.environ.get("SPEED", 1.0))}}).encode()
req = urllib.request.Request(f"https://api.elevenlabs.io/v1/text-to-speech/{vid}?output_format=wav_48000", data=telo, method="POST",
                             headers={"xi-api-key": klic(kl), "Content-Type": "application/json", "Accept": "audio/mpeg"})
try:
    r = urllib.request.urlopen(req, timeout=120)
except urllib.error.HTTPError as e:
    print("HTTP", e.code, e.read()[:600].decode(errors="replace")); sys.exit(1)
open(vystup, "wb").write(r.read())
print("ok", vystup, "| character-cost:", r.headers.get("character-cost"))
