# Celá věta nově z TTS (klon vlastního hlasu) místo hlasu Gemini: původní zvuk beze změny, jen v úseku řeči Gemini ztlumený
# o 35 dB; nová věta od T0; delší konec = zastavený poslední snímek s jemným přiblížením k obličeji.
# python -I nova_veta.py zdroj.mp4 veta.wav T0 vystup.mp4
import sys, math, subprocess
import numpy as np
import cv2

SRC, VETA, T0, OUT = sys.argv[1], sys.argv[2], float(sys.argv[3]), sys.argv[4]
SR, FPS, W, H = 48000, 24, 1280, 720
REC_GEMINI = (7.58, 9.86)          # řeč Gemini v originále (z obálky)
UTLUM_OD, UTLUM_DO = 7.40, 9.95    # ztlumení původní stopy (s rezervou)
STRED, ZOOM_KONEC = (630, 300), 1.035


def dek(cesta, ch):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", cesta, "-vn", "-ac", str(ch), "-ar", str(SR), "-f", "f32le", "-"],
                       capture_output=True, check=True).stdout
    x = np.frombuffer(r, np.float32).astype(np.float64)
    return x.reshape(-1, ch) if ch > 1 else x


orig = dek(SRC, 2)[:10 * SR]
m = orig.mean(axis=1)
v = dek(VETA, 1)
h = 480
e = 20 * np.log10(np.sqrt((v[:len(v) // h * h].reshape(-1, h) ** 2).mean(1)) + 1e-9)
hl = np.where(e > e.max() - 35)[0]
v = v[hl[0] * h:min(len(v), (hl[-1] + 1) * h + int(0.05 * SR))]
akt = np.repeat(e[hl[0]:hl[0] + len(v) // h] > -40, h)
zisk = np.sqrt(np.mean(m[int(REC_GEMINI[0] * SR):int(REC_GEMINI[1] * SR)] ** 2)) / np.sqrt(np.mean(v[:len(akt)][akt] ** 2))
v *= zisk * 10 ** (float(__import__('os').environ.get('EXTRA_DB', 0)) / 20)  # doladění na hlasitost originálu
konec_reci = T0 + len(v) / SR
n_ext = max(0, math.ceil((konec_reci + 0.30 - 10.0) * FPS))
n_snimku = 240 + n_ext
N = n_snimku * SR // FPS
g = np.ones(N)
i0, i1 = int(UTLUM_OD * SR), int(UTLUM_DO * SR)
g[i0:i1] = 10 ** (-35 / 20)
rampa = np.hanning(2 * int(0.04 * SR) + 1)
rampa /= rampa.sum()
g = np.convolve(g, rampa, mode="same")
g[:i0 - int(0.1 * SR)] = 1.0
g[i1 + int(0.1 * SR):] = 1.0
mix = np.zeros((N, 2))
mix[:len(orig)] = orig * g[:len(orig), None]
j0 = int(T0 * SR)
mix[j0:j0 + len(v)] += v[:, None]
spicka = np.abs(mix).max()
if spicka > 0.97:
    mix *= 0.97 / spicka
print(f"věta {len(v) / SR:.2f} s od {T0:.2f} do {konec_reci:.2f} s, zisk {20 * np.log10(zisk):+.1f} dB; "
      f"zastavený konec {n_ext} snímků ({n_ext / FPS:.2f} s), celkem {n_snimku} snímků = {N / SR:.3f} s, špička {20 * np.log10(spicka):.1f} dBFS")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-c:a", "pcm_f32le", "mix.wav"],
               input=mix.astype(np.float32).tobytes(), check=True)

# obraz: původní snímky beze změny, pak zastavený poslední snímek s plynulým přiblížením (YUV, bez převodu do RGB)
V = W * H * 3 // 2
dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", SRC, "-f", "rawvideo", "-pix_fmt", "yuv420p", "-"], stdout=subprocess.PIPE)
enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                        "-i", "mix.wav", "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "slow", "-crf", "16",
                        "-colorspace", "smpte170m", "-color_primaries", "bt709", "-color_trc", "iec61966-2-1", "-color_range", "tv",
                        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", "-movflags", "+faststart", OUT], stdin=subprocess.PIPE)
posledni, n = None, 0
while True:
    b = dec.stdout.read(V)
    if len(b) < V:
        break
    enc.stdin.write(b)
    posledni = np.frombuffer(b, np.uint8)
    n += 1
Y = posledni[:W * H].reshape(H, W)
U = posledni[W * H:W * H * 5 // 4].reshape(H // 2, W // 2)
Vp = posledni[W * H * 5 // 4:].reshape(H // 2, W // 2)
for k in range(1, n_ext + 1):
    t = k / n_ext
    s = 1 + (ZOOM_KONEC - 1) * (t * t * (3 - 2 * t))
    sw, sh = W / s, H / s
    x0 = min(max(STRED[0] - sw / 2, 0), W - sw)
    y0 = min(max(STRED[1] - sh / 2, 0), H - sh)
    roviny = []
    for P, f in ((Y, 1), (U, 2), (Vp, 2)):
        M = np.float32([[s, 0, -s * x0 / f], [0, s, -s * y0 / f]])
        roviny.append(cv2.warpAffine(P, M, (P.shape[1], P.shape[0]), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REPLICATE).tobytes())
    enc.stdin.write(b"".join(roviny))
    n += 1
enc.stdin.close()
enc.wait()
print("snímků zapsáno:", n, "| ffmpeg:", enc.returncode)
