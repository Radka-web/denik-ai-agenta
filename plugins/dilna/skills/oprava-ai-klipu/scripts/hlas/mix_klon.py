"""Smíchá převedený hlas (klon vlastního hlasu) s ruchy klipu.
- zarovná převedený hlas na původní (posun po 10 ms, kontrola po úsecích řeči),
- srovná jeho hlasitost na původní hlas,
- původní stopu ztlumí jen tam, kde zní převedený hlas (rozšířeno o okraje, plynulé náběhy);
  mimo řeč zůstávají původní ruchy beze změny.
Použití: python -I mix_klon.py puvodni_stereo.wav puvodni_mono.wav prevod.wav vystup.wav
"""
import subprocess
import sys

import numpy as np

f_orig, f_mono, f_prev, f_out = sys.argv[1:5]
sr = 48000


def nacti(cesta, kanaly):
    """Dekóduje libovolný zvuk přes ffmpeg na float32 48 kHz."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", cesta, "-f", "f32le", "-ac", str(kanaly), "-ar", str(sr), "-"],
                         check=True, capture_output=True).stdout
    x = np.frombuffer(raw, dtype=np.float32).copy()
    return x.reshape(-1, kanaly) if kanaly > 1 else x


o = nacti(f_orig, 2)
m = nacti(f_mono, 1)
p = nacti(f_prev, 1)
N = len(o)
K = 480  # 10 ms


def obalka(x):
    n = len(x) // K
    return np.sqrt((x[:n * K].reshape(n, K) ** 2).mean(axis=1) + 1e-12)


def db(x):
    return 20 * np.log10(x + 1e-12)


def posun(a, c, max_kroku=30):
    ea, ec = np.log(obalka(a)), np.log(obalka(c))
    n = min(len(ea), len(ec))
    ea, ec = ea[:n] - ea[:n].mean(), ec[:n] - ec[:n].mean()
    nej, lag = -9.0, 0
    for k in range(-max_kroku, max_kroku + 1):
        x, y = (ea[k:], ec[:n - k]) if k >= 0 else (ea[:n + k], ec[-k:])
        r = float(np.dot(x, y) / (np.linalg.norm(x) * np.linalg.norm(y) + 1e-9))
        if r > nej:
            nej, lag = r, k
    return -lag * K, nej


lag, r = posun(m, p)
print(f"celkový posun převedeného hlasu: {lag / sr * 1000:+.0f} ms (shoda obálek {r:.3f})")
if lag > 0:
    p = np.concatenate([p[lag:], np.zeros(lag, np.float32)])
elif lag < 0:
    p = np.concatenate([np.zeros(-lag, np.float32), p[:lag]])
p = np.pad(p, (0, max(0, N - len(p))))[:N]

USEKY = [("Tak, a jdeme na to", 0.0, 1.6), ("Musím to přelézt", 2.8, 5.3), ("Ahoj, zdravím… agenta", 8.4, 12.1)]
if len(sys.argv) > 5:  # vlastní úseky řeči: "a-b,a-b"
    USEKY = [(f"řeč {u}", *(float(v) for v in u.split("-"))) for u in sys.argv[5].split(",")]
print("--- zbytkový posun po úsecích řeči (cíl 0 ms) ---")
for popis, a, b in USEKY:
    i0, i1 = int(a * sr), int(b * sr)
    l2, r2 = posun(m[i0:i1], p[i0:i1], 15)
    print(f"   {popis:24s} {l2 / sr * 1000:+5.0f} ms, shoda obálek {r2:.3f}")

# kde zní převedený hlas: obálka nad -40 dBFS aspoň 30 ms v kuse (šum převodu kolem -55 dB se nepočítá),
# rozšířit o 60 ms na okraje slov, plynulý náběh 40 ms
ep = obalka(p)
hlas = db(ep) > -40
zacatek = None
for i, v in enumerate(np.append(hlas, False)):
    if v and zacatek is None:
        zacatek = i
    elif not v and zacatek is not None:
        if i - zacatek < 3:
            hlas[zacatek:i] = False
        zacatek = None
roz = 6
hlas_roz = np.convolve(hlas.astype(float), np.ones(2 * roz + 1), mode="same") > 0
maska = np.repeat(hlas_roz.astype(np.float32), K)
maska = np.pad(maska, (0, N - len(maska)))[:N]
rampa = np.hanning(2 * 1920 + 1).astype(np.float32)  # 40 ms na každou stranu
rampa /= rampa.sum()
maska = np.clip(np.convolve(maska, rampa, mode="same"), 0, 1)
UTLUM = 10 ** (-35 / 20)
zisk_orig = 1 - maska * (1 - UTLUM)

# hlasitost převedeného hlasu = hlasitost původního hlasu v místech řeči
akt = np.repeat(hlas, K)
akt = np.pad(akt, (0, N - len(akt)))[:N]
g = np.sqrt((m[akt] ** 2).mean()) / (np.sqrt((p[akt] ** 2).mean()) + 1e-9)
print(f"zisk převedeného hlasu: {20 * np.log10(g):+.1f} dB")
p *= g

mix = o * zisk_orig[:, None] + p[:, None]
spicka = float(np.abs(mix).max())
print(f"špička mixu {db(spicka):.1f} dBFS")
if spicka > 0.97:
    mix *= 0.97 / spicka
    print("   mix ztlumen na -0,3 dBFS")
mix = mix.astype(np.float32)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(sr), "-ac", "2", "-i", "-",
                "-c:a", "pcm_s24le", f_out], input=mix.tobytes(), check=True)

print("--- přehled po 0,5 s: původní | převedený | výstup (dB), ztlumení původní stopy ---")
eo, epp, ex = obalka(m), obalka(p), obalka(mix.mean(axis=1))
for t in np.arange(0, N / sr - 0.25, 0.5):
    i, j = int(t * 100), int(t * 100) + 50
    zt = float(zisk_orig[int(t * sr):int((t + 0.5) * sr)].min())
    print(f"  {t:5.1f} s  {db(eo[i:j].max()):6.1f} | {db(epp[i:j].max()):6.1f} | {db(ex[i:j].max()):6.1f}"
          f"   původní ztlumena až na {db(zt):6.1f} dB")
print(f"uloženo {f_out}, {len(mix)} vzorků = {len(mix) / sr:.4f} s")
