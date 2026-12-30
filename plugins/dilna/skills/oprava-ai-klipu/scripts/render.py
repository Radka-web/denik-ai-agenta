"""Nahrazení textů ve videu. Pro každý snímek: podklad P0 i opravený P0' posunout kamerou, rozostřit a upravit kontrast
podle parametry.json; v oblastech textu odhadnout stín (poměr jasu na čistém pozadí) a masku komára (nohy, tělo);
výstup = komár z originálu + nový text se stínem. Režim 'ladeni' ukládá diagnostiku pro vybrané snímky."""
import sys
import json
import os
import subprocess
import cv2
import numpy as np

SRC, PAR, PODKLAD, OUT, REZIM = sys.argv[1:6]
LADIT = [int(x) for x in sys.argv[6].split(",")] if len(sys.argv) > 6 else []
W_, H_ = 1280, 720

par = json.load(open(PAR))
oblasti = json.load(open(f"{PODKLAD}/oblasti.json"))
P1 = cv2.imread(f"{PODKLAD}/podklad_novy.png").astype(np.float32)
P1bg = cv2.imread(f"{PODKLAD}/podklad_prazdny.png").astype(np.float32) if os.path.exists(f"{PODKLAD}/podklad_prazdny.png") else P1
ink_s = cv2.imread(f"{PODKLAD}/inkoust_stary.png", 0).astype(np.float32) / 255
ink_n = cv2.imread(f"{PODKLAD}/inkoust_novy.png", 0).astype(np.float32) / 255
# čisté pozadí ve snímku 0: daleko od starého i nového písma
pismo0 = ((ink_s > 0.08) | (ink_n > 0.08)).astype(np.uint8)
pozadi0 = (1 - cv2.dilate(pismo0, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))).astype(np.float32)
# staré písmo s rezervou na překreslování AI (režim "vymazat")
stare_pismo0 = cv2.dilate((ink_s > 0.06).astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))).astype(np.float32)

dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", SRC, "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE)
enc = dec_yuv = None
if REZIM == "video":
    # výstup se skládá v YUV: neupravené pixely zůstanou bit po bitu původní (převod RGB tam a zpět ve ffmpeg posouvá barvy)
    dec_yuv = subprocess.Popen(["ffmpeg", "-v", "error", "-i", SRC, "-f", "rawvideo", "-pix_fmt", "yuv420p", "-"], stdout=subprocess.PIPE)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", f"{W_}x{H_}", "-r", "24",
                            "-i", "-", "-i", SRC, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "slow", "-crf", "15",
                            "-colorspace", "smpte170m", "-color_primaries", "bt709",
                            "-color_trc", "iec61966-2-1", "-color_range", "tv", "-c:a", "copy", "-movflags", "+faststart", OUT],
                           stdin=subprocess.PIPE)
# BT.601, omezený rozsah: změna BGR -> změna Y, U, V
KY = 219 / 255 * np.array([0.114, 0.587, 0.299])
KU = 224 / 255 * np.array([0.5, -0.331264, -0.168736])
KV = 224 / 255 * np.array([-0.081312, -0.418688, 0.5])


def zapis_yuv(delta):
    yuv = np.frombuffer(dec_yuv.stdout.read(W_ * H_ * 3 // 2), np.uint8)
    Y = yuv[:W_ * H_].reshape(H_, W_).astype(np.float32)
    U = yuv[W_ * H_:W_ * H_ * 5 // 4].reshape(H_ // 2, W_ // 2).astype(np.float32)
    V = yuv[W_ * H_ * 5 // 4:].reshape(H_ // 2, W_ // 2).astype(np.float32)
    dY = delta @ KY
    dU = (delta @ KU).reshape(H_ // 2, 2, W_ // 2, 2).mean(axis=(1, 3))
    dV = (delta @ KV).reshape(H_ // 2, 2, W_ // 2, 2).mean(axis=(1, 3))
    planes = [np.clip(np.round(P + d), 0, 255).astype(np.uint8) for P, d in ((Y, dY), (U, dU), (V, dV))]
    enc.stdin.write(b"".join(p.tobytes() for p in planes))

ELL = lambda k: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))


def lum(img):
    return img[..., 0] * 0.114 + img[..., 1] * 0.587 + img[..., 2] * 0.299


def normconv(v, w, s):
    num = cv2.GaussianBlur(v * w, (0, 0), s)
    den = cv2.GaussianBlur(w, (0, 0), s)
    return num, den



# světlejší šedá kolem karty (volitelně, sede.json v podkladu)
_sede = [c for c in (f"{PODKLAD}/sede.json", f"{PODKLAD}/../sede.json") if os.path.exists(c)]
sede = json.load(open(_sede[0])) if _sede else None
sede_cache = {}


def prebarvi_sedou(out, orig, M):
    """Mimo kartu: čisté pozadí a stín poměrem jasu na novou šedou, tenké tmavé nohy beze změny,
    světlejší (průsvitná křídla) posunout podle toho, nakolik kryjí pozadí."""
    if "P0n" not in sede_cache:
        kx0, ky0, kx1, ky1 = sede["karta_vnitrek"]
        stara, nova, bila = float(sede["seda_stara"]), np.array(sede["seda_nova_bgr"], np.float32), float(sede["karta_bila"])
        Lp = lum(P0)
        P0n = P0 * (nova / stara)  # šedá a stín karty: poměrem
        hrana = Lp > stara + 2      # vyhlazená hrana karty mezi šedou a bílou: lineárně 166 -> nová, 250 -> 250
        P0n[hrana] = (nova + (P0 - stara) * ((bila - nova) / (bila - stara)))[hrana]
        py, sy = sede["horni_pruh_y"], float(sede["horni_pruh_seda"])
        P0n[:py, kx0:kx1] = P0[:py, kx0:kx1] * (nova / sy)
        R0 = np.ones(Lp.shape, np.float32)
        R0[ky0:ky1, kx0:kx1] = 0
        for zx0, zy0, zx1, zy1 in sede.get("zachovat", []):  # např. posuvník: beze změny
            R0[zy0:zy1, zx0:zx1] = 0
        sede_cache.update(P0n=np.clip(P0n, 0, 255).astype(np.float32), R0=R0)
    Bo = cv2.warpAffine(P0, M, (W_, H_), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    Bn = cv2.warpAffine(sede_cache["P0n"], M, (W_, H_), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    R = cv2.warpAffine(sede_cache["R0"], M, (W_, H_), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    C = orig
    Lc, Lb = lum(C), np.maximum(lum(Bo), 1.0)
    # světlá strana: krytí pozadí
    aw = np.clip((Lc - Lb) / np.maximum(250.0 - Lb, 5.0), 0, 1)[..., None]
    svetla = C + (1 - aw) * (Bn - Bo)
    # tmavá strana: hladká vrstva stínu (uzávěr odstraní tenké nohy), noha = výrazně tmavší než stín
    r = np.where(R > 0.5, Lc / Lb, 1.0).astype(np.float32)
    s = cv2.GaussianBlur(cv2.morphologyEx(r, cv2.MORPH_CLOSE, ELL(21)), (0, 0), 2.0)
    an = np.clip((s - r) / 0.25, 0, 1)[..., None]
    tmava = an * C + (1 - an) * C * (Bn / np.maximum(Bo, 1.0))
    nova = np.where((Lc >= Lb)[..., None], svetla, tmava)
    return R[..., None] * nova + (1 - R[..., None]) * out


# skleněná věž v pozadí fotky (volitelně, vez.json vedle podkladu)
vez = None
if os.path.exists(f"{PODKLAD}/../vez.json"):
    _vc = json.load(open(f"{PODKLAD}/../vez.json"))
    _vd = os.path.dirname(os.path.abspath(f"{PODKLAD}/../vez.json"))
    sys.path.insert(0, _vd)
    from vez import Vez
    vez = Vez(cv2.imread(f"{_vd}/{_vc['snimek_ref']}"), f"{_vd}/{_vc['pohyb']}", par, cv2.imread(f"{_vd}/{_vc['snimek_lampy']}"),
              cv2.imread(f"{_vd}/{_vc['snimek_domy']}") if 'snimek_domy' in _vc else None)

i = 0
P0 = None
diag = []
while True:
    buf = dec.stdout.read(W_ * H_ * 3)
    if len(buf) < W_ * H_ * 3:
        break
    C_full = np.frombuffer(buf, np.uint8).reshape(H_, W_, 3)
    if P0 is None:
        P0 = C_full.astype(np.float32)
        ref = cv2.imread(f"{PODKLAD}/../snimek0.png")
        if ref is not None:
            print("shoda snímku 0 s podkladem (max |rozdíl|):", float(np.abs(ref.astype(np.float32) - P0).max()))
    orig = C_full.astype(np.float32)
    out = orig.copy()
    if vez is not None:
        out = vez.slozit(i, out)
    M_kamera = np.array(par["M"][i])
    sg, a, b = par["sigma"][i], par["a"][i], par["b"][i]
    posun_spodek = par.get("posun_spodek")
    warpy = {}

    def skupina(sk):
        """Pohyb a posunuté podklady skupiny rámečků (spodní blok může mít vlastní posun proti kameře)."""
        if sk not in warpy:
            M = M_kamera.copy()
            if sk == "spodek" and posun_spodek is not None:
                M[:, 2] += np.array(posun_spodek[i])
            wl = lambda img, fl=cv2.INTER_LANCZOS4: cv2.warpAffine(img, M, (W_, H_), flags=fl, borderMode=cv2.BORDER_REPLICATE)
            warpy[sk] = (M, wl(P0), wl(P1), wl(P1bg), wl(stare_pismo0, cv2.INTER_LINEAR), wl(pozadi0, cv2.INTER_LINEAR))
        return warpy[sk]

    for o in oblasti:
        M, W0, W1, W1bg, Wst, Wb = skupina("hlava" if o["jmeno"] in ("jmeno", "datum", "prispevek") else "spodek")
        x0, y0, x1, y1 = o["box"]
        p = (M[:, :2] @ np.array([[x0, y0], [x1, y1]], float).T).T + M[:, 2]
        PAD = 24  # kontext pro odhad stínu
        X0, Y0 = max(0, int(p[0, 0]) - PAD), max(0, int(p[0, 1]) - PAD)
        X1, Y1 = min(W_, int(p[1, 0]) + PAD + 1), min(H_, int(p[1, 1]) + PAD + 1)
        if p[1, 1] < 2 or p[0, 1] > H_ - 2 or p[1, 0] < 2 or p[0, 0] > W_ - 2 or X1 - X0 < 2 * PAD or Y1 - Y0 < 2 * PAD:
            continue   # kamera rámeček vysunula z obrazu
        C = orig[Y0:Y1, X0:X1]
        B0 = a *(cv2.GaussianBlur(W0[Y0:Y1, X0:X1], (0, 0), sg) if sg > 0 else W0[Y0:Y1, X0:X1]) + b
        B1 = a * (cv2.GaussianBlur(W1[Y0:Y1, X0:X1], (0, 0), sg) if sg > 0 else W1[Y0:Y1, X0:X1]) + b
        if o.get("rezim") == "vymazat":
            # bez nohou (hlavička): staré písmo ze snímku dokreslit z okolí (křídlo zůstane), nový text natisknout násobením
            C8 = np.clip(C + 0.5, 0, 255).astype(np.uint8)
            Cc = cv2.inpaint(C8, (Wst[Y0:Y1, X0:X1] > 0.5).astype(np.uint8), 4, cv2.INPAINT_TELEA).astype(np.float32)
            B1bg = a * (cv2.GaussianBlur(W1bg[Y0:Y1, X0:X1], (0, 0), sg) if sg > 0 else W1bg[Y0:Y1, X0:X1]) + b
            # dokreslení jen u křídla (kde se snímek liší od podkladu i po rozmazání), jinde čistý syntetický podklad
            D_lp = np.abs(cv2.GaussianBlur(C, (0, 0), 4.0) - cv2.GaussianBlur(B0, (0, 0), 4.0)).max(axis=2)
            u_kridla = cv2.GaussianBlur(cv2.dilate((D_lp > 10).astype(np.uint8), ELL(15)).astype(np.float32), (0, 0), 3.0)[..., None]
            O = u_kridla * (Cc * np.clip(B1 / np.maximum(B1bg, 1.0), 0, 1.5)) + (1 - u_kridla) * B1
            wr = np.zeros(C.shape[:2], np.float32)
            wr[max(0, int(round(p[0, 1] - Y0 - 2.5))):int(round(p[1, 1] - Y0 + 2.5)),
               max(0, int(round(p[0, 0] - X0 - 3.5))):int(round(p[1, 0] - X0 + 3.5))] = 1.0
            wr = cv2.GaussianBlur(wr, (0, 0), 1.5)[..., None]
            out[Y0:Y1, X0:X1] = wr * O + (1 - wr) * out[Y0:Y1, X0:X1]
            continue
        bgm = (Wb[Y0:Y1, X0:X1] > 0.99).astype(np.float32)
        ratio = lum(C) / np.maximum(lum(B0), 1.0)
        # 1) mapa poměru vyplněná přes písmo, 2) uzávěr odstraní tenké tmavé struktury (nohy), zůstane stín
        num, den = normconv(ratio, bgm, 1.5)
        r_fill = np.where(den > 1e-3, num / np.maximum(den, 1e-3), 1.0).astype(np.float32)
        r_close = cv2.morphologyEx(r_fill, cv2.MORPH_CLOSE, ELL(31))
        # stín na kartě je neutrálně šedý, tělo komára hnědé: teplé ztmavení do stínu nepatří
        teple = ((C[..., 2] / np.maximum(B0[..., 2], 1.0)) / np.maximum(C[..., 0] / np.maximum(B0[..., 0], 1.0), 0.05) > 1.12) & (ratio < 0.92)
        noha = ((r_fill / np.maximum(r_close, 1e-3) < 0.62) | (r_fill < 0.3) | teple).astype(np.uint8)
        noha = cv2.dilate(noha, ELL(5)).astype(np.float32)
        wS = bgm * (1 - noha)
        num, den = normconv(ratio, wS, 2.5)
        num2, den2 = normconv(ratio, wS, 9.0)
        S = np.where(den > 0.05, num / np.maximum(den, 1e-3), np.where(den2 > 0.02, num2 / np.maximum(den2, 1e-3), 1.0))
        S = np.clip(S, 0.3, 1.1).astype(np.float32)[..., None]
        E0, E1 = S * B0, S * B1
        # rozdíl tolerantní k posunu o 1 px: překreslená písmena AI se o pixel hýbou, noha ne
        Ep = cv2.copyMakeBorder(E0, 1, 1, 1, 1, cv2.BORDER_REPLICATE)
        hh, ww = C.shape[:2]
        D = np.min([np.abs(C - Ep[1 + dy:1 + dy + hh, 1 + dx:1 + dx + ww]).max(axis=2)
                    for dy in (-1, 0, 1) for dx in (-1, 0, 1)], axis=0)
        D = cv2.GaussianBlur(D, (0, 0), 0.7)
        jadro = cv2.morphologyEx((D > 45).astype(np.uint8), cv2.MORPH_OPEN, ELL(3))
        # díry uvnitř těla (barva těla = barva starého písma) vyplnit, okraj vzít ostřeji
        plne = cv2.morphologyEx(jadro, cv2.MORPH_CLOSE, ELL(7)).astype(np.float32)
        okraj = cv2.dilate(plne, ELL(5)) * np.clip((D - 6) / 18.0, 0, 1)
        jadro = np.maximum(plne, okraj)
        # komár je i po silném rozmazání vidět; překreslená písmena AI ne (inkoustu je stejně)
        D_lp = np.abs(cv2.GaussianBlur(C, (0, 0), 4.0) - cv2.GaussianBlur(E0, (0, 0), 4.0)).max(axis=2)
        komar = cv2.dilate((D_lp > 18).astype(np.uint8), ELL(15)).astype(np.float32)
        # komár nemá nic modrého: modré pixely (odznak 👍 slitý se špičkou nohy) do masky nepatří
        modra = ((((C[..., 0] - C[..., 2]) > 30) & (C[..., 0] > C[..., 1] + 10))
                 | (((C[..., 2] - C[..., 0]) > 100) & (C[..., 2] > 150))).astype(np.uint8)  # i sytě žluté smajlíky
        modra = cv2.dilate(modra, ELL(3)).astype(np.float32)
        alfa = (jadro * komar * (1 - modra))[..., None]
        O = alfa * C + (1 - alfa) * E1
        # váha jen této oblasti: obdélník oblasti po posunu kamerou (+2,5 px), měkký okraj
        wr = np.zeros(C.shape[:2], np.float32)
        wr[max(0, int(round(p[0, 1] - Y0 - 2.5))):int(round(p[1, 1] - Y0 + 2.5)),
           max(0, int(round(p[0, 0] - X0 - 3.5))):int(round(p[1, 0] - X0 + 3.5))] = 1.0
        wr = cv2.GaussianBlur(wr, (0, 0), 1.5)[..., None]
        out[Y0:Y1, X0:X1] = wr * O + (1 - wr) * out[Y0:Y1, X0:X1]
        if i in LADIT:
            z = lambda m: cv2.resize(np.clip(m, 0, 255).astype(np.uint8), None, fx=2, fy=2, interpolation=cv2.INTER_NEAREST)
            g = lambda m: cv2.cvtColor((np.clip(m, 0, 1) * 255).astype(np.uint8), cv2.COLOR_GRAY2BGR)
            diag.append((i, o["jmeno"], np.vstack([z(C), z(out[Y0:Y1, X0:X1]), z(g(alfa[..., 0])), z(g((S[..., 0] - 0.3) / 0.8))])))
    if sede is not None:
        out = prebarvi_sedou(out, orig, M_kamera)
    if enc:
        zapis_yuv(np.clip(out, 0, 255) - orig)
    if i in LADIT:
        cv2.imwrite(f"{OUT}_snimek_{i:03d}.png", np.clip(out + 0.5, 0, 255).astype(np.uint8))
    i += 1
    if REZIM != "video" and LADIT and i > max(LADIT):
        break

dec.stdout.close()
dec.wait()
if dec_yuv:
    dec_yuv.stdout.close()
    dec_yuv.wait()
if enc:
    enc.stdin.close()
    enc.wait()
print("snímků:", i)
for (fi, name, img) in diag:
    cv2.imwrite(f"{OUT}_diag_{fi:03d}_{name}.png", img)
