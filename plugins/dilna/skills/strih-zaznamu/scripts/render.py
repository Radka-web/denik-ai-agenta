#!/usr/bin/env python3
"""Render střihu ze strih.json: návrh MP4, číslovaný seznam střihů, kontaktní arch a timeline pro Resolve.

Zvuk je páteř: úseky ze zvuku z pultu (nebo jiného zdroje) jdou za sebou s prolnutím.
Obraz se k němu dopočítá přes sync.json, takže záběr hudebníka sedí na to, co hraje.
Záběr „volne“ (publikum, exteriér) bere obraz z udaného času souboru bez synchronu.

strih.json (v dílně):
{
 "nazev": "koncert", "verze": 1,
 "format": {"w": 1920, "h": 1080, "fps": 25},
 "zvuk": {"useky": [{"od": 812.4, "do": 851.2},                 # čas ve zdroji (výchozí zdroj = reference sync)
                    {"od": 1405.0, "do": 1460.0, "prolnuti": 1.0, "zdroj": "ID"}],
          "nabeh": 0.3, "dozvuk": 2.0, "hlasitost": -14},
 "strihy": [{"id": "s01", "kamera": "kamera2_C0003", "delka": 3.2, "pozn": "celek sálu"},
            {"id": "s02", "kamera": "kamera1_C0001", "delka": 2.0, "volne": 120.5, "pozn": "publikum"},
            {"id": "s03", "kamera": "kamera3_C0002", "delka": 4.0, "vyrez": {"x": 0.5, "y": 0.4, "z": 1.3}}],
 "titulky": [{"png": "titulky/uvod.png", "od": 1.0, "do": 5.0, "prolnuti": 0.6}],
 "barvy": {"kamera2_C0003": "eq=brightness=0.02:saturation=1.05"}       # klíč = id souboru nebo kamera
}
"kamera" = id souboru z material.json. "vyrez" = střed výřezu (0–1 v celém snímku zdroje) a přiblížení (>= 1);
bez "vyrez" se snímek vyplní kolem středu (u 9:16 ze 16:9 tedy střed). "cely": true = celý snímek s pruhy.
Úsek zvuku navíc: "zisk" (dB; řeč bývá v záznamu o 10–15 dB tišší než zpěv, srovnat ji), "dozvuk" (s; potlesk
na konci úseku dozní, prolnutí do dalšího pak stačí krátké), "filtr" (ffmpeg, např. volume='…':eval=frame).
Obraz: "z_cerne": s (roztmívání na začátku), "do_cerne": {"od", "delka"} (zatmívačka, titulky zůstanou nad černou).

Použití: render.py <dilna> [--strih strih.json] [--rychle] [--cesty windows|linux] [--jen-kontrola]
Výstupy do dilna/vystup/: <nazev>_vNN_navrh.mp4, <nazev>_strihy_vNN.md/.jpg, <nazev>_timeline_vNN.otio/.fcpxml/.edl
"""
import argparse
import json
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path


def spust(prikaz, zachyt=False):
    r = subprocess.run([str(x) for x in prikaz], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"{' '.join(str(x) for x in prikaz[:8])} …\n{r.stderr[-1500:]}")
    return r.stderr if zachyt else None


def cas(t: float) -> str:
    m, s = divmod(max(0.0, t), 60)
    return f"{int(m)}:{s:05.2f}"


def win_cesta(p: str) -> str:
    if p.startswith("/mnt/") and len(p) > 6 and p[6] == "/":
        return p[5].upper() + ":\\" + p[7:].replace("/", "\\")
    # název distribuce WSL: STRIH_WSL_DISTRO, jinak WSL_DISTRO_NAME (nastavuje WSL samo), jinak Ubuntu
    distro = os.environ.get("STRIH_WSL_DISTRO") or os.environ.get("WSL_DISTRO_NAME") or "Ubuntu"
    return f"\\\\wsl.localhost\\{distro}" + p.replace("/", "\\")


class Osa:
    """Mapování času výsledného videa na čas zdroje zvuku a na čas reference sync."""

    def __init__(self, zvuk: dict, sync: dict, material: dict):
        self.useky = []
        ref = sync["reference"]
        t = 0.0
        media = {z["id"]: z for z in material["soubory"]}
        for i, u in enumerate(zvuk["useky"]):
            zdroj = u.get("zdroj", ref)
            delka = float(u["do"]) - float(u["od"])
            if delka <= 0:
                raise ValueError(f"zvukový úsek {i+1}: do <= od")
            prol = float(u.get("prolnuti", 0.0)) if i else 0.0
            if zdroj not in media or float(u["od"]) < 0 or float(u["do"]) > media[zdroj]["trvani"] + 0.0005:
                raise ValueError(f"zvukový úsek {i+1}: rozsah mimo {zdroj}")
            if prol < 0 or (i and prol > self.useky[-1]["delka"] - self.useky[-1]["prolnuti"] + 1e-9):
                raise ValueError(f"zvukový úsek {i+1}: prolnutí se nevejde do předchozího úseku")
            if prol >= delka:
                raise ValueError(f"zvukový úsek {i+1}: prolnutí delší než úsek")
            start = t - prol
            self.useky.append({"zdroj": zdroj, "od": float(u["od"]), "do": float(u["do"]), "delka": delka,
                               "prolnuti": prol, "start": start})
            t = start + delka
        self.trvani = t
        self.sync = sync["soubory"]
        self.ref = ref
        self.material = {z["id"]: z for z in material["soubory"]}

    def vlastnik(self, t: float) -> int:
        idx = 0
        for i, u in enumerate(self.useky):
            if t >= u["start"] - 1e-9:
                idx = i
        return idx

    def hranice(self):
        return [u["start"] for u in self.useky[1:]]

    def ref_cas(self, t: float, usek: int = None) -> float:
        """Čas reference pro čas výsledku t. usek = index zvukového úseku, ke kterému obraz patří
        (u klipu na snímkové mřížce se může začátek zaokrouhlit o kus snímku před hranici úseku)."""
        u = self.useky[self.vlastnik(t) if usek is None else usek]
        t_zdroje = u["od"] + (t - u["start"])
        if u["zdroj"] == self.ref:
            return t_zdroje
        s = self.sync.get(u["zdroj"])
        if not s or s["stav"] == "nenalezeno":
            raise ValueError(f"zvukový zdroj {u['zdroj']} není synchronizovaný, obraz pod ním musí být 'volne'")
        return t_zdroje * (1 + s["b"]) + s["a"]

    def cas_souboru(self, soubor: str, t_ref: float) -> float:
        s = self.sync.get(soubor)
        if s is None or s.get("stav") == "nenalezeno":
            raise ValueError(f"{soubor}: chybí potvrzený synchron, zadej volne nebo oprav sync.json")
        return (t_ref - s["a"]) / (1 + s["b"]) - s.get("zpozdeni_obrazu_ms", 0) / 1000.0


def rozpis(strih: dict, osa: Osa, fps: float):
    """Z délek střihů udělá klipy na snímkové mřížce; střih přes hranici zvukových úseků rozdělí."""
    klipy, varovani = [], []
    t = 0.0
    hranice = osa.hranice()
    for n, s in enumerate(strih["strihy"], 1):
        if t >= osa.trvani - 1e-6:
            varovani.append(f"střih {n} ({s.get('id')}) je za koncem zvuku, vynechán")
            continue
        konec = min(t + float(s["delka"]), osa.trvani)
        if n == len(strih["strihy"]) and konec < osa.trvani - 1e-6:
            varovani.append(f"poslední střih prodloužen o {osa.trvani - konec:.2f} s na konec zvuku")
            konec = osa.trvani
        kusy = [t] + [h for h in hranice if t + 1e-6 < h < konec - 1e-6] + [konec]
        if len(kusy) > 2 and "volne" not in s:
            varovani.append(f"střih {n} ({s.get('id')}) přechází přes hranici zvukového úseku v {cas(kusy[1])}: "
                            f"rozdělen, v obraze bude skok; lépe střih posunout na hranici")
        for k0, k1 in zip(kusy[:-1], kusy[1:]):
            f0, f1 = round(k0 * fps), round(k1 * fps)
            if f1 <= f0:
                continue
            # úsek zvuku určuje střed kusu, ne zaokrouhlený první snímek (ten může padnout před hranici)
            idx = osa.vlastnik((k0 + k1) / 2)
            krok = f1 - f0
            if "volne" not in s:
                audio = osa.useky[idx]["zdroj"]
                ba = osa.sync.get(audio, {}).get("b", 0) if audio != osa.ref else 0
                bv = osa.sync.get(s["kamera"], {}).get("b", 0)
                chyba = abs((1 + ba) / (1 + bv) - 1)
                if chyba:
                    krok = max(1, min(krok, int(0.5 / chyba)))
            for zac in range(f0, f1, krok):
                klipy.append({"n": n, "strih": s, "f0": zac, "f1": min(f1, zac + krok), "usek": idx})
        t = konec
    if t < osa.trvani - 1e-6:
        raise ValueError(f"střihy pokrývají {t:.2f} s, zvuk má {osa.trvani:.2f} s: chybí {osa.trvani - t:.2f} s obrazu")
    return klipy, varovani


def zdroj_klipu(k: dict, osa: Osa, fps: float):
    s = k["strih"]
    soubor = s["kamera"]
    z = osa.material.get(soubor)
    if not z:
        raise ValueError(f"střih {k['n']}: neznámý soubor {soubor}")
    t0 = k["f0"] / fps
    if "volne" in s:
        posun = t0 - next(kk["f0"] for kk in osa._klipy if kk["n"] == k["n"]) / fps
        src = float(s["volne"]) + posun
        t_ref = None
    else:
        t_ref = osa.ref_cas(t0, k.get("usek"))
        src = osa.cas_souboru(soubor, t_ref)
    dur = (k["f1"] - k["f0"]) / fps
    if src < -0.02 or src + dur > z["trvani"] + 0.02:
        raise ValueError(f"střih {k['n']} ({s.get('id')}): {soubor} v potřebném čase nenatáčel "
                         f"(potřeba {src:.2f}–{src + dur:.2f} s, soubor má {z['trvani']:.2f} s)")
    return z, max(0.0, src), t_ref


def filtr_obrazu(z: dict, s: dict, w: int, h: int, fps: float, barvy: dict, t0: float = None, dur: float = None) -> str:
    """Filtr obrazu statického klipu (pevný výřez). Klipy s pohybem kamery (x_body, priblizeni) kreslí
    render_klip_kamera v Pythonu; t0 a dur zůstávají kvůli zpětné kompatibilitě volání."""
    f = []
    if z.get("prokladane"):
        mode = "send_field" if fps > (z.get("fps") or fps) + 0.01 else "send_frame"
        f.append(f"bwdif=mode={mode}")
    f.append(f"fps={fps}")
    ob = z.get("obsah")  # skutečná plocha obrazu bez černých pruhů: všechny výřezy se počítají z ní
    if ob:
        f.append(f"crop=iw*{ob[2] - ob[0]:.5f}:ih*{ob[3] - ob[1]:.5f}:iw*{ob[0]:.5f}:ih*{ob[1]:.5f}")
        pomer = ((ob[2] - ob[0]) * (z.get("w") or 16)) / max(1e-6, (ob[3] - ob[1]) * (z.get("h") or 9))
        if w / h > pomer * 1.05 and not s.get("vyplnit"):
            # užší obraz (mobil) do širokého výstupu: ostrý uprostřed, po stranách jeho rozmazaná ztmavená kopie
            f.append(f"split[pp][ff];[pp]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},"
                     f"boxblur=28:2,eq=brightness=-0.07:saturation=0.85[bg];[ff]scale=-2:{h}:flags=lanczos[fg];"
                     f"[bg][fg]overlay=(W-w)/2:0")
            korekce = barvy.get(z["id"]) or barvy.get(z.get("kamera", ""))
            if korekce:
                f.append(korekce)
            if s.get("filtr"):
                f.append(s["filtr"])
            f.append("setsar=1,format=yuv420p")
            return ",".join(f)
    if s.get("cely"):  # celý snímek s pruhy (letterbox), jen na výslovné přání
        f.append(f"scale={w}:{h}:force_original_aspect_ratio=decrease:flags=lanczos,"
                 f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2")
    else:
        # vyplnit formát a vyříznout kolem středu x, y (0–1 v celém snímku zdroje), přiblížení z >= 1
        v = s.get("vyrez") or {}
        zoom = max(1.0, float(v.get("z", 1.0)))
        x, y = float(v.get("x", 0.5)), float(v.get("y", 0.5))
        cw, ch = int(w / zoom) // 2 * 2, int(h / zoom) // 2 * 2
        f.append(f"scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos")
        f.append(f"crop={cw}:{ch}:'min(max(0,{x}*iw-{cw}/2),iw-{cw})':'min(max(0,{y}*ih-{ch}/2),ih-{ch})'")
        if zoom > 1.0:
            f.append(f"scale={w}:{h}:flags=lanczos")
    korekce = barvy.get(z["id"]) or barvy.get(z.get("kamera", ""))
    if korekce:
        f.append(korekce)
    if s.get("filtr"):  # filtr jen pro tento střih, např. eq=brightness=-0.25 pod závěrečný titulek
        f.append(s["filtr"])
    f.append("setsar=1,format=yuv420p")
    return ",".join(f)


def plynule(u: float) -> float:
    u = min(max(u, 0.0), 1.0)
    return u * u * (3 - 2 * u)  # pomalý rozjezd i dojezd


def kamera_v_case(v: dict, u: float):
    """Virtuální kamera v podílu střihu u (0–1): střed x, y (0–1 ve snímku zdroje) a přiblížení z.
    v = "vyrez": x, y, z, volitelně x_body [[u, x], …] (sledování osoby) a priblizeni {z, x, y, od, do}."""
    x, y = float(v.get("x", 0.5)), float(v.get("y", 0.5))
    zz = max(1.0, float(v.get("z", 1.0)))
    body = v.get("x_body") or ([[0.0, x], [1.0, float(v["x_konec"])]] if "x_konec" in v else None)
    if body:
        b = sorted((float(a), float(c)) for a, c in body)
        if u <= b[0][0]:
            x = b[0][1]
        elif u >= b[-1][0]:
            x = b[-1][1]
        else:
            for (u0, x0), (u1, x1) in zip(b[:-1], b[1:]):
                if u0 <= u <= u1:
                    x = x0 + (x1 - x0) * (u - u0) / max(u1 - u0, 1e-9)
                    break
    p = v.get("priblizeni")
    if p:
        od, do = float(p.get("od", 0.0)), float(p.get("do", 1.0))
        k = plynule((u - od) / max(do - od, 1e-9))
        zz += (max(1.0, float(p["z"])) - zz) * k
        x += (float(p.get("x", x)) - x) * k
        y += (float(p.get("y", y)) - y) * k
    return x, y, zz


def ma_pohyb(s: dict) -> bool:
    v = s.get("vyrez") or {}
    return bool(v.get("x_body") or v.get("priblizeni") or "x_konec" in v)


def rozmer_zdroje(z: dict):
    w, h = int(z["w"]), int(z["h"])
    return (h, w) if str(z.get("rotace") or "") in ("90", "-90", "270", "-270") else (w, h)


def dekoduj(z: dict, src: float, n: int, fps: float):
    """ffmpeg vrací syrové snímky BGR ve velikosti zdroje, na mřížce výstupu (stejné časy jako statický render)."""
    vf = []
    if z.get("prokladane"):
        vf.append(f"bwdif=mode={'send_field' if fps > (z.get('fps') or fps) + 0.01 else 'send_frame'}")
    vf.append(f"fps={fps}")
    vf.append(f"settb=1/1000000,trim=start_pts={round(round(src * fps) / fps * 1e6)},setpts=PTS-STARTPTS")
    return subprocess.Popen(["ffmpeg", "-nostdin", "-loglevel", "error", "-copyts", "-start_at_zero",
                             "-noaccurate_seek", "-ss", f"{max(0, src - 1 / fps):.6f}", "-i", z["cesta"],
                             "-frames:v", str(n), "-vf", ",".join(vf), "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                            stdout=subprocess.PIPE)


def vykresli(img, w: int, h: int, x: float, y: float, zz: float, obsah=None):
    """Výřez s přesností na zlomky pixelu (žádné cukání při pomalém posunu a přiblížení).
    obsah = plocha obrazu bez černých pruhů [x0,y0,x1,y1]; x, y se pak vztahují k ní."""
    import cv2
    import numpy as np
    if obsah:
        H0, W0 = img.shape[:2]
        img = img[int(round(obsah[1] * H0)):int(round(obsah[3] * H0)), int(round(obsah[0] * W0)):int(round(obsah[2] * W0))]
    sh, sw = img.shape[:2]
    base_h = min(sh, sw * h / w)
    base_w = base_h * w / h
    cw, ch = base_w / zz, base_h / zz
    x0 = min(max(0.0, x * sw - cw / 2), sw - cw)
    y0 = min(max(0.0, y * sh - ch / 2), sh - ch)
    s = w / cw
    M = np.array([[s, 0, -x0 * s], [0, s, -y0 * s]], dtype=np.float64)
    return cv2.warpAffine(img, M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def snimek_kamery(z: dict, s: dict, t_soubor: float, u: float, w: int, h: int, fps: float):
    """Jeden snímek pohyblivého výřezu (pro kontrolu obrazem): stejný model kamery jako render."""
    import numpy as np
    sw, sh = rozmer_zdroje(z)
    proc = dekoduj(z, t_soubor, 1, fps)
    buf = proc.stdout.read(sw * sh * 3)
    proc.wait()
    if len(buf) < sw * sh * 3:
        return None
    img = np.frombuffer(buf, np.uint8).reshape(sh, sw, 3)
    return vykresli(img, w, h, *kamera_v_case(s.get("vyrez") or {}, u), obsah=z.get("obsah"))


def render_klip_kamera(z, s, src, n, w, h, fps, korekce, preset, crf, cil, t0_strihu, dur_strihu):
    """Klip s pohybem kamery (sledování osoby, přiblížení): snímky ze zdroje, výřez v Pythonu, kódování ffmpeg."""
    import numpy as np
    sw, sh = rozmer_zdroje(z)
    dec = dekoduj(z, src, n, fps)
    enc = subprocess.Popen(["ffmpeg", "-nostdin", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
                            "-s", f"{w}x{h}", "-r", str(fps), "-i", "-", "-vf",
                            (korekce + "," if korekce else "") + "setsar=1,format=yuv420p", "-c:v", "libx264",
                            "-preset", str(preset), "-crf", str(crf), "-r", str(fps), "-video_track_timescale", "90000",
                            str(cil)], stdin=subprocess.PIPE)
    velikost = sw * sh * 3
    v = s.get("vyrez") or {}
    for j in range(n):
        buf = dec.stdout.read(velikost)
        if len(buf) < velikost:
            break
        img = np.frombuffer(buf, np.uint8).reshape(sh, sw, 3)
        u = (src - t0_strihu + (j + 0.5) / fps) / max(dur_strihu, 1e-6)
        enc.stdin.write(vykresli(img, w, h, *kamera_v_case(v, u), obsah=z.get("obsah")).tobytes())
    enc.stdin.close()
    enc.wait()
    dec.stdout.close()
    dec.wait()
    if enc.returncode != 0:
        raise RuntimeError(f"kódování pohyblivého klipu selhalo: {cil}")


def render_zvuk(osa: Osa, zvuk: dict, dilna: Path, prac: Path) -> Path:
    vstupy, retez = [], []
    for i, u in enumerate(osa.useky):
        z = osa.material[u["zdroj"]]
        vstupy += ["-i", z["cesta"]]
        # volby úseku ze strih.json: "zisk" dB (srovnat řeč se zpěvem), "filtr" (ffmpeg, např. průběh hlasitosti
        # volume='...':eval=frame), "dozvuk" s (potlesk dozní, než nastoupí další úsek; prolnutí pak stačí krátké)
        p = zvuk["useky"][i]
        navic = (f",volume={float(p['zisk']):.2f}dB" if p.get("zisk") else "") + (f",{p['filtr']}" if p.get("filtr") else "")
        if p.get("obalka"):  # průběh hlasitosti v úseku: [[s od začátku úseku, dB], …], mezi body lineárně (podkres
            body = sorted((float(a), float(b)) for a, b in p["obalka"])  # pod vypravěčem, pak naplno)
            e = f"({body[-1][1]})"
            for (t0, g0), (t1, g1) in reversed(list(zip(body[:-1], body[1:]))):
                e = f"if(lt(t,{t1}),({g0})+(({g1})-({g0}))*(t-({t0}))/({max(t1 - t0, 1e-3)}),{e})"
            navic += f",volume='pow(10,(if(lt(t,{body[0][0]}),({body[0][1]}),{e}))/20)':eval=frame"
        if p.get("dozvuk"):
            navic += f",afade=t=out:st={max(0.0, u['delka'] - float(p['dozvuk'])):.3f}:d={float(p['dozvuk']):.3f}"
        retez.append(f"[{i}:a:0]atrim={u['od']:.4f}:{u['do']:.4f},asetpts=PTS-STARTPTS,"
                     f"aresample=48000,aformat=channel_layouts=stereo{navic}[u{i}]")
    posledni = "u0"
    for i in range(1, len(osa.useky)):
        d = osa.useky[i]["prolnuti"]
        if d > 0:
            retez.append(f"[{posledni}][u{i}]acrossfade=d={d:.3f}:c1=tri:c2=tri[x{i}]")
        else:
            retez.append(f"[{posledni}][u{i}]concat=n=2:v=0:a=1[x{i}]")
        posledni = f"x{i}"
    # náběh a dozvuk celého videa jen na zvuk večera, ne na vypravěče (jinak zeslábne jeho poslední věta)
    nabeh, dozvuk = float(zvuk.get("nabeh", 0.3)), float(zvuk.get("dozvuk", 2.0))
    retez.append(f"[{posledni}]afade=t=in:st=0:d={nabeh},"
                 f"afade=t=out:st={max(0, osa.trvani - dozvuk):.3f}:d={dozvuk}[vecer]")
    posledni = "vecer"
    # vypravěč: hotové nahrávky položené přes zvuk večera na čas výsledku ("vypravec": [{"soubor", "od", "zisk"}]);
    # amix bez normalizace, aby nezeslabil zvuk večera; podkres pod hlasem stáhnout v úseku ("zisk"/"obalka")
    for j, v in enumerate(zvuk.get("vypravec", [])):
        vstupy += ["-i", str((dilna / v["soubor"]).resolve())]
        zp = int(round(float(v["od"]) * 1000))
        zisk = f",volume={float(v['zisk']):.2f}dB" if v.get("zisk") else ""
        filtr = f",{v['filtr']}" if v.get("filtr") else ""  # např. agate na nádechy vypravěče
        retez.append(f"[{len(osa.useky) + j}:a:0]aresample=48000,aformat=channel_layouts=stereo{filtr}{zisk},"
                     f"adelay={zp}|{zp}[n{j}]")
    if zvuk.get("vypravec"):
        n = len(zvuk["vypravec"])
        retez.append(f"[{posledni}]" + "".join(f"[n{j}]" for j in range(n)) +
                     f"amix=inputs={n + 1}:duration=first:normalize=0[smix]")
        posledni = "smix"
    retez.append(f"[{posledni}]anull[ven]")
    surovy = prac / "zvuk_surovy.wav"
    spust(["ffmpeg", "-nostdin", "-y", "-loglevel", "error", *vstupy, "-filter_complex", ";".join(retez),
           "-map", "[ven]", "-c:a", "pcm_s24le", surovy])
    import soundfile as sf
    samples = sf.info(str(surovy)).frames
    if abs(samples - round(osa.trvani * 48000)) > 48 * len(osa.useky):
        raise ValueError(f"Zvuk má {samples / 48000:.4f} s, plán {osa.trvani:.4f} s")
    cil = float(zvuk.get("hlasitost", -14))
    mereni = spust(["ffmpeg", "-nostdin", "-hide_banner", "-i", surovy, "-af",
                    f"loudnorm=I={cil}:TP=-1:LRA=20:print_format=json", "-f", "null", "-"], zachyt=True)
    j = json.loads(mereni[mereni.rfind("{"):mereni.rfind("}") + 1])
    hotovy = prac / "zvuk.wav"
    spust(["ffmpeg", "-nostdin", "-y", "-loglevel", "error", "-i", surovy, "-af",
           f"loudnorm=I={cil}:TP=-1:LRA=20:measured_I={j['input_i']}:measured_TP={j['input_tp']}:"
           f"measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}:"
           f"linear=true,aresample=48000", "-ar", "48000", "-c:a", "pcm_s24le", hotovy])
    return hotovy


def timeline(klipy, osa: Osa, strih: dict, fps: float, cesty: str, cil: Path, mix: Path = None):
    try:
        import opentimelineio as otio
    except ImportError:
        return ["timeline: chybí opentimelineio (venv strih)"]
    def tc_rate(rate):
        for n in (24000, 30000, 60000):
            if abs(rate - n / 1001) < 0.0001:
                return n / 1001
        return rate
    RT = otio.opentime.RationalTime
    TR = otio.opentime.TimeRange
    tl = otio.schema.Timeline(name=f"{strih.get('nazev', 'strih')} v{strih.get('verze', 1)}")
    tl.global_start_time = RT(0, fps)
    v1 = otio.schema.Track(name="V1", kind=otio.schema.TrackKind.Video)
    a1 = otio.schema.Track(name="A1", kind=otio.schema.TrackKind.Audio)
    pr = (lambda p: win_cesta(p)) if cesty == "windows" else (lambda p: p)
    for k in klipy:
        z, src, _ = k["zdroj"]
        rate = z.get("fps") or fps
        ref = otio.schema.ExternalReference(target_url=pr(z.get("cesta_original") or z["cesta"]),
                                            available_range=TR(RT(0, rate), RT(round(z["trvani"] * rate), rate)))
        clip = otio.schema.Clip(name=f"{k['n']:02d} {k['strih'].get('id', '')} {z['id']}", media_reference=ref,
                                source_range=TR(RT(round(src * rate), rate), RT(k["f1"] - k["f0"], fps)))
        clip.metadata["strih"] = {"cislo": k["n"], "id": k["strih"].get("id"), "pozn": k["strih"].get("pozn", "")}
        v1.append(clip)
    starts = [round(u["start"] * fps) for u in osa.useky]
    ends = [round((u["start"] + u["delka"]) * fps) for u in osa.useky]
    cuts = [0] + [(left + right) // 2 for left, right in zip(ends, starts[1:])] + [ends[-1]]
    for i, u in enumerate(osa.useky):
        z = osa.material[u["zdroj"]]
        rate = fps
        ref = otio.schema.ExternalReference(target_url=pr(z.get("cesta_original") or z["cesta"]),
                                            available_range=TR(RT(0, rate), RT(round(z["trvani"] * rate), rate)))
        if i and ends[i-1] > starts[i]:
            a1.append(otio.schema.Transition(
                transition_type=otio.schema.TransitionTypes.SMPTE_Dissolve,
                in_offset=RT(cuts[i] - starts[i], fps),
                out_offset=RT(ends[i-1] - cuts[i], fps)))
        a1.append(otio.schema.Clip(name=f"zvuk {i+1}", media_reference=ref,
                                   source_range=TR(RT(round(u["od"] * fps) + cuts[i] - starts[i], fps),
                                                   RT(cuts[i+1] - cuts[i], fps))))
    tl.tracks.append(v1)
    tl.tracks.append(a1)
    zpravy = []
    otio.adapters.write_to_file(tl, str(cil.with_suffix(".otio")))
    for pripona, adapter in ((".fcpxml", "fcpx_xml"), (".edl", "cmx_3600")):
        try:
            if adapter == "cmx_3600":
                jen_obraz = otio.schema.Timeline(name=tl.name)
                edl_track = v1.clone()
                for clip, k in zip(edl_track, klipy):
                    z, _, _ = k["zdroj"]
                    if z.get("timecode"):
                        rate = z.get("fps") or fps
                        tc = otio.opentime.from_timecode(z["timecode"], tc_rate(rate))
                        clip.source_range = TR(tc + clip.source_range.start_time, clip.source_range.duration)
                        ref = clip.media_reference
                        ref.available_range = TR(tc, ref.available_range.duration)
                jen_obraz.tracks.append(edl_track)
                otio.adapters.write_to_file(jen_obraz, str(cil.with_suffix(pripona)), adapter_name=adapter, rate=tc_rate(fps))
            else:
                from pathlib import PureWindowsPath
                if mix is None:
                    raise ValueError("pro FCPXML chybí vyrenderovaný mix")
                xml = tl.clone()
                audio = xml.tracks[1]
                del audio[:]
                import soundfile as sf
                wav = sf.info(str(mix))
                interval = TR(RT(0, wav.samplerate), RT(wav.frames, wav.samplerate))
                mix_ref = otio.schema.ExternalReference(target_url=pr(str(mix)), available_range=interval)
                # Délku klipu vyjádřit na projektové mřížce pro adaptér FCPXML.
                # WAV končí nejvýše o polovinu snímku od konce obrazu.
                audio.append(otio.schema.Clip(name="Mix", media_reference=mix_ref,
                             source_range=TR(RT(0, fps), RT(min(klipy[-1]["f1"], wav.frames * fps / wav.samplerate), fps))))
                for clip in xml.find_clips():
                    path = clip.media_reference.target_url
                    clip.media_reference.target_url = (PureWindowsPath(path) if cesty == "windows"
                                                      else Path(path)).as_uri()
                from fractions import Fraction
                from xml.etree import ElementTree as ET
                root = ET.fromstring(otio.adapters.write_to_string(xml, adapter_name=adapter))
                resources = root.find("resources")
                formats = {}
                def format_media(rate, width, height):
                    ntsc = next((n for n in (24000, 30000, 60000) if abs(rate - n/1001) < 0.005), None)
                    exact = Fraction(ntsc, 1001) if ntsc else Fraction(str(rate)).limit_denominator(100000)
                    key = (exact, width, height)
                    if key not in formats:
                        ident = f"mediaFormat{len(formats)+1}"
                        resources.insert(0, ET.Element("format", id=ident, width=str(width), height=str(height),
                                         frameDuration=f"{exact.denominator}/{exact.numerator}s"))
                        formats[key] = ident
                    return formats[key]
                fmt = strih.get("format", {})
                root.find(".//sequence").set("format", format_media(fps, fmt.get("w", 1920), fmt.get("h", 1080)))
                assets = {a.get("src"): a for a in resources.findall("asset")}
                for k, clip in zip(klipy, xml.tracks[0]):
                    z = k["zdroj"][0]
                    if z.get("w") and z.get("h") and z.get("fps"):
                        asset = assets[clip.media_reference.target_url]
                        asset.set("format", format_media(z["fps"], z["w"], z["h"]))
                        for item in root.findall(f"asset-clip[@ref='{asset.get('id')}']"):
                            item.set("format", asset.get("format"))
                ET.ElementTree(root).write(cil.with_suffix(pripona), encoding="utf-8", xml_declaration=True)
        except Exception as e:  # noqa: BLE001
            zpravy.append(f"timeline {pripona}: {e}")
    return zpravy


def kontaktni_arch(video: Path, klipy, fps: float, cil: Path):
    from PIL import Image, ImageDraw, ImageFont
    stredy, cisla = [], []
    for k in klipy:
        if cisla and cisla[-1] == k["n"]:
            continue
        stredy.append((k["f0"] + k["f1"]) / 2 / fps)
        cisla.append(k["n"])
    sloupce = 6
    w, h = 320, 180
    radky = math.ceil(len(stredy) / sloupce)
    arch = Image.new("RGB", (sloupce * w, radky * h), (12, 12, 16))
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 26)
    except OSError:
        font = ImageFont.load_default()
    tmp = cil.parent / "_snimek.jpg"
    for i, (t, n) in enumerate(zip(stredy, cisla)):
        spust(["ffmpeg", "-nostdin", "-y", "-loglevel", "error", "-ss", f"{t:.3f}", "-i", video, "-frames:v", "1",
               "-vf", f"scale={w}:{h}", tmp])
        im = Image.open(tmp).convert("RGB")
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, 52, 34], fill=(0, 0, 0))
        d.text((6, 3), f"{n}", fill=(255, 210, 90), font=font)
        arch.paste(im, ((i % sloupce) * w, (i // sloupce) * h))
    tmp.unlink(missing_ok=True)
    arch.save(cil, quality=88)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dilna", type=Path)
    ap.add_argument("--strih", default="strih.json")
    ap.add_argument("--rychle", action="store_true", help="návrh v 1280x720, rychlé kódování")
    ap.add_argument("--cesty", choices=["windows", "linux"], default="windows", help="cesty médií v timeline")
    ap.add_argument("--jen-kontrola", action="store_true", help="jen ověřit strih.json, nic nerenderovat")
    a = ap.parse_args()

    dilna = a.dilna.resolve()
    strih = json.loads((dilna / a.strih).read_text(encoding="utf-8"))
    material = json.loads((dilna / "material.json").read_text(encoding="utf-8"))
    sync = json.loads((dilna / "sync.json").read_text(encoding="utf-8"))
    fmt = strih.get("format", {})
    fps = float(fmt.get("fps", 25))
    w, h = int(fmt.get("w", 1920)), int(fmt.get("h", 1080))
    if a.rychle:
        w, h = (w * 2 // 3) // 2 * 2, (h * 2 // 3) // 2 * 2

    osa = Osa(strih["zvuk"], sync, material)
    klipy, varovani = rozpis(strih, osa, fps)
    osa._klipy = klipy
    chyby = []
    for k in klipy:
        try:
            k["zdroj"] = zdroj_klipu(k, osa, fps)
            st = sync["soubory"].get(k["strih"]["kamera"], {}).get("stav")
            if "volne" not in k["strih"] and st in ("slabe", "nenalezeno"):
                varovani.append(f"střih {k['n']}: kamera {k['strih']['kamera']} má synchronizaci '{st}'")
        except ValueError as e:
            chyby.append(str(e))
    for v in varovani:
        print("POZOR", v)
    if chyby:
        for c in chyby:
            print("CHYBA", c)
        sys.exit(1)
    pocet = len({k["n"] for k in klipy})
    print(f"Kontrola prošla: {pocet} střihů, {len(osa.useky)} zvukových úseků, délka {cas(osa.trvani)}")
    if a.jen_kontrola:
        return

    verze = int(strih.get("verze", 1))
    vystup = dilna / "vystup"
    prac = dilna / "render_tmp"
    shutil.rmtree(prac, ignore_errors=True)
    prac.mkdir(parents=True)
    vystup.mkdir(exist_ok=True)

    preset, crf = ("veryfast", 23) if a.rychle else ("slow", 17)
    zacatky_strihu = {}  # číslo střihu -> (čas začátku v souboru, celková délka) kvůli posunu výřezu
    for k in klipy:
        if k["n"] not in zacatky_strihu:
            zacatky_strihu[k["n"]] = [k["zdroj"][1], 0.0]
        zacatky_strihu[k["n"]][1] += (k["f1"] - k["f0"]) / fps
    seznam = []
    for i, k in enumerate(klipy):
        z, src, _ = k["zdroj"]
        n_snimku = k["f1"] - k["f0"]
        soubor = prac / f"k{i:04d}.mp4"
        if ma_pohyb(k["strih"]):
            korekce = strih.get("barvy", {}).get(z["id"]) or strih.get("barvy", {}).get(z.get("kamera", ""))
            if k["strih"].get("filtr"):
                korekce = ",".join(x for x in (korekce, k["strih"]["filtr"]) if x)
            render_klip_kamera(z, k["strih"], src, n_snimku, w, h, fps, korekce, preset, crf, soubor,
                               *zacatky_strihu[k["n"]])
        else:
            spust(["ffmpeg", "-nostdin", "-y", "-loglevel", "error", "-copyts", "-start_at_zero",
                   "-noaccurate_seek", "-ss", f"{max(0, src - 1 / fps):.6f}", "-i", z["cesta"],
                   "-frames:v", n_snimku, "-vf", filtr_obrazu(z, k["strih"], w, h, fps, strih.get("barvy", {}))
                   + f",settb=1/1000000,trim=start_pts={round(round(src * fps) / fps * 1e6)},setpts=PTS-STARTPTS",
                   "-an", "-c:v", "libx264", "-preset", preset, "-crf", crf, "-r", fps,
                   "-video_track_timescale", "90000", soubor])
        pocet_v = subprocess.check_output([
            "ffprobe", "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=nb_frames", "-of", "csv=p=0", str(soubor)
        ], text=True).strip()
        if pocet_v != str(n_snimku):
            raise ValueError(f"střih {k['n']}, {z['id']}: {pocet_v} snímků místo {n_snimku}")
        seznam.append(f"file '{soubor}'")
        print(f"\r obraz {i + 1}/{len(klipy)}", end="", flush=True)
    print()
    (prac / "seznam.txt").write_text("\n".join(seznam) + "\n")
    obraz = prac / "obraz.mp4"
    spust(["ffmpeg", "-nostdin", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", prac / "seznam.txt",
           "-c", "copy", obraz])
    zvuk = render_zvuk(osa, strih["zvuk"], dilna, prac)

    nazev = strih.get("nazev", "strih")
    cil = vystup / f"{nazev}_v{verze:02d}_navrh.mp4"
    titulky = strih.get("titulky", [])
    # obraz pod titulky: "z_cerne" = roztmívání na začátku (s), "do_cerne" = {"od", "delka"} zatmívačka,
    # po ní zůstane černá; titulky leží nad ní (závěrečné logo na černé)
    z_cerne, do_cerne = float(strih.get("z_cerne") or 0), strih.get("do_cerne")
    prikaz = ["ffmpeg", "-nostdin", "-y", "-loglevel", "error", "-i", obraz, "-i", zvuk]
    if titulky or z_cerne or do_cerne:
        graf, posledni = [], "0:v"
        zaklad = ([f"fade=t=in:st=0:d={z_cerne:.3f}"] if z_cerne else []) + (
            [f"fade=t=out:st={float(do_cerne['od']):.3f}:d={float(do_cerne['delka']):.3f}"] if do_cerne else [])
        if zaklad:
            graf.append(f"[0:v]{','.join(zaklad)}[zakl]")
            posledni = "zakl"
        for j, t in enumerate(titulky):
            # PNG se čte jen po dobu zobrazení titulku (ne v každém snímku celého videa) a posune se na svůj čas
            dur = float(t["do"]) - float(t["od"])
            prikaz += ["-loop", "1", "-framerate", str(fps), "-t", f"{dur:.3f}", "-i", dilna / t["png"]]
            d = min(float(t.get("prolnuti", 0.5)), dur / 2)
            graf.append(f"[{j + 2}:v]scale={w}:{h},format=rgba,fade=t=in:st=0:d={d}:alpha=1,"
                        f"fade=t=out:st={dur - d:.3f}:d={d}:alpha=1,setpts=PTS+{float(t['od']):.3f}/TB[t{j}]")
            graf.append(f"[{posledni}][t{j}]overlay=x={t.get('x', 0)}:y={t.get('y', 0)}:eof_action=pass[v{j}]")
            posledni = f"v{j}"
        prikaz += ["-filter_complex", ";".join(graf), "-map", f"[{posledni}]", "-map", "1:a",
                   "-c:v", "libx264", "-preset", preset, "-crf", crf, "-pix_fmt", "yuv420p"]
    else:
        prikaz += ["-map", "0:v", "-map", "1:a", "-c:v", "copy"]
    prikaz += ["-c:a", "aac", "-b:a", "320k", "-ar", "48000", "-ac", "2", "-movflags", "+faststart", cil]
    spust(prikaz)

    radky = [f"# Střihy {nazev} v{verze:02d}", "",
             f"Délka {cas(osa.trvani)}, {pocet} střihů. Číslo = pořadí v této verzi; id zůstává stejné při úpravách.", "",
             "| č. | id | ve videu | kamera / soubor | čas v záznamu | délka | poznámka |",
             "|---|---|---|---|---|---|---|"]
    for k in klipy:
        z, src, t_ref = k["zdroj"]
        s = k["strih"]
        v_zaznamu = f"ref {cas(t_ref)}" if t_ref is not None else f"volně {cas(src)}"
        radky.append(f"| {k['n']} | {s.get('id', '')} | {cas(k['f0'] / fps)} | {z['id']} | {v_zaznamu} "
                     f"(soubor {cas(src)}) | {(k['f1'] - k['f0']) / fps:.2f} s | {s.get('pozn', '')} |")
    radky += ["", "Zvukové úseky:", ""]
    for i, u in enumerate(osa.useky, 1):
        radky.append(f"- {i}. {u['zdroj']} {cas(u['od'])}–{cas(u['do'])} ({u['delka']:.1f} s), ve videu od "
                     f"{cas(max(0, u['start']))}{', prolnutí ' + str(u['prolnuti']) + ' s' if u['prolnuti'] else ''}")
    if varovani:
        radky += ["", "Upozornění:", ""] + [f"- {v}" for v in varovani]
    (vystup / f"{nazev}_strihy_v{verze:02d}.md").write_text("\n".join(radky) + "\n", encoding="utf-8")
    kontaktni_arch(cil, klipy, fps, vystup / f"{nazev}_strihy_v{verze:02d}.jpg")
    mix = vystup / f"{nazev}_mix_v{verze:02d}.wav"
    shutil.copyfile(zvuk, mix)
    for zprava in timeline(klipy, osa, strih, fps, a.cesty, vystup / f"{nazev}_timeline_v{verze:02d}", mix):
        print("POZOR", zprava)
    shutil.rmtree(prac, ignore_errors=True)
    print(f"Hotový návrh: {cil}")


if __name__ == "__main__":
    main()
