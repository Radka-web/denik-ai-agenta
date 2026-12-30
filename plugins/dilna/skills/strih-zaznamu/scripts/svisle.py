#!/usr/bin/env python3
"""Výřez pro verzi na výšku (9:16): vždy vycentrovat hlavní osobu (zpěváka, sólistu, člověka, nebo věc),
nikdy mezeru mezi dvěma uříznutými lidmi (pravidlo z 20. 11. 2026).

Postup pro každý střih:
  1. Snímky ze začátku, středu a konce střihu (ze zdroje, kde je render opravdu vezme).
  2. Kdo je hlavní: Gemini 4 Argon (AGY) podle popisu "kdo" (u střihu, jinak "kdo" v souboru, jinak
     "hlavní účinkující") vrátí rámeček hlavy a postavy a ostatní lidi. Bez Argonu (--bez-argonu)
     rozhodne YOLO (postavy) a YuNet (tváře): největší postava s tváří blízko středu.
  3. Výřez: střed na hlavě hlavní osoby, celá postava se musí vejít (když je širší než výřez, aspoň hlava
     s rezervou). V tomto rozsahu vybere polohu, která co nejméně přeřízne ostatní lidi.
  4. Osoba se měří v pěti okamžicích střihu; když se pohne, výřez ji plynule doprovodí (vyrez.x_body),
     vyhlazeně, ale tak, aby byla v každém z těch okamžiků celá uvnitř.
  5. Bez lidí: nejvýraznější místo obrazu (hrany a pohyb).
Na konci náhled výřezů (vystup/<nazev>_vyrezy.jpg) ke kontrole okem; ruční oprava = "vyrez" + "rucne": true
(ty skript nepřepíše).

Použití: svisle.py <dilna> [--strih strih_svisle.json] [--prepsat] [--bez-argonu]
"""
import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render import Osa, rozpis, zdroj_klipu, kamera_v_case  # noqa: E402

MODEL_TVARE = Path.home() / ".local/share/opencv-modely/face_detection_yunet_2023mar.onnx"
MODEL_YOLO = Path.home() / ".local/share/opencv-modely/yolo11n.pt"
PODILY = [0.08, 0.3, 0.5, 0.7, 0.92]  # kde ve střihu se osoba měří (podíl délky)


def snimek(cesta, t):
    cap = cv2.VideoCapture(cesta)
    cap.set(cv2.CAP_PROP_POS_MSEC, max(0.0, t) * 1000)
    ok, sn = cap.read()
    cap.release()
    return sn if ok else None


class Detektor:
    def __init__(self):
        self.tvare = cv2.FaceDetectorYN.create(str(MODEL_TVARE), "", (320, 320), 0.6, 0.3, 50)
        self.yolo = None
        try:
            import os
            os.environ.setdefault("YOLO_VERBOSE", "False")
            from ultralytics import YOLO
            self.yolo = YOLO(str(MODEL_YOLO) if MODEL_YOLO.exists() else "yolo11n.pt")
        except Exception as e:  # noqa: BLE001
            print(f"YOLO nedostupné ({str(e)[:60]}), jen tváře")

    def lide(self, sn):
        """Seznam osob: dict(postava=[x0,y0,x1,y1], hlava=[...] nebo None), souřadnice 0–1."""
        h, w = sn.shape[:2]
        maly = cv2.resize(sn, (960, int(960 * h / w)))
        mh, mw = maly.shape[:2]
        self.tvare.setInputSize((mw, mh))
        _, f = self.tvare.detect(maly)
        tvare = [] if f is None else [[x / mw, y / mh, (x + fw) / mw, (y + fh) / mh] for x, y, fw, fh in f[:, :4]]
        postavy = []
        if self.yolo is not None:
            r = self.yolo.predict(sn, classes=[0], conf=0.35, verbose=False, device="cpu")[0]
            postavy = [[x0 / w, y0 / h, x1 / w, y1 / h] for x0, y0, x1, y1 in r.boxes.xyxy.cpu().numpy()]
        osoby = [{"postava": p, "hlava": None} for p in postavy]
        for t in tvare:  # tvář přiřadit postavě, ve které leží; jinak samostatná osoba
            cx, cy = (t[0] + t[2]) / 2, (t[1] + t[3]) / 2
            kand = [o for o in osoby if o["postava"][0] <= cx <= o["postava"][2] and o["postava"][1] <= cy <= o["postava"][3]]
            if kand:
                o = min(kand, key=lambda o: abs((o["postava"][0] + o["postava"][2]) / 2 - cx))
                if o["hlava"] is None:
                    o["hlava"] = t
            else:
                osoby.append({"postava": [t[0] - (t[2] - t[0]), t[1], t[2] + (t[2] - t[0]), min(1, t[3] + 3 * (t[3] - t[1]))], "hlava": t})
        return osoby


def vyrazne_misto(sn, sn2=None):
    """Bez lidí: těžiště hran (a pohybu, když je druhý snímek) v ose x, 0–1."""
    sedy = cv2.cvtColor(cv2.resize(sn, (320, 180)), cv2.COLOR_BGR2GRAY).astype(np.float32)
    energie = np.abs(cv2.Sobel(sedy, cv2.CV_32F, 1, 0)) + np.abs(cv2.Sobel(sedy, cv2.CV_32F, 0, 1))
    if sn2 is not None:
        s2 = cv2.cvtColor(cv2.resize(sn2, (320, 180)), cv2.COLOR_BGR2GRAY).astype(np.float32)
        energie += 3 * np.abs(s2 - sedy)
    sloupce = energie.sum(axis=0)
    sloupce = np.convolve(sloupce, np.ones(40) / 40, mode="same")
    return float(np.argmax(sloupce) / len(sloupce))


def argon_hlavni(snimky, popisy, davka=30):
    """snimky: {jmeno: obraz}, popisy: {jmeno: kdo}. Vrátí {jmeno: dict(hlava, postava, dalsi, vec)} v 0–1."""
    vysledek, jmena = {}, list(snimky)
    for i in range(0, len(jmena), davka):
        cast = jmena[i:i + davka]
        vysledek.update(_argon_davka({j: snimky[j] for j in cast}, {j: popisy[j] for j in cast}))
    return vysledek


def _argon_davka(snimky, popisy):
    if not snimky:
        return {}
    with tempfile.TemporaryDirectory() as tmp:
        for j, obraz in snimky.items():
            h, w = obraz.shape[:2]
            cv2.imwrite(str(Path(tmp) / j), cv2.resize(obraz, (960, int(960 * h / w))), [cv2.IMWRITE_JPEG_QUALITY, 88])
        skupiny = {}
        for j in snimky:
            skupiny.setdefault(popisy[j], []).append(j)
        seznam = "; ".join(f"{', '.join(js)}: {kdo}" for kdo, js in skupiny.items())
        prompt = ("Ve složce jsou snímky z koncertu. Prohlédni si je nástrojem na čtení souborů; nic nespouštěj, "
                  "neinstaluj ani nezapisuj. U každého najdi HLAVNÍ OSOBU podle popisu: " + seznam + ". "
                  "Vrať POUZE JSON pole [{\"snimek\":\"…\",\"hlava\":[ymin,xmin,ymax,xmax],\"postava\":[ymin,xmin,ymax,xmax],"
                  "\"dalsi\":[[ymin,xmin,ymax,xmax],…],\"jistota\":0-1}] v celých číslech 0–1000. hlava = jen hlava hlavní osoby; "
                  "postava = její tělo bez rekvizit, které drží (boa, nástroj), ty nezahrnuj; dalsi = postavy ostatních lidí. "
                  "Když hlavní osoba na snímku není, dej hlava a postava null a nejvýraznější věc do \"vec\":[ymin,xmin,ymax,xmax].")
        # POZOR: posílá snímky ze záznamu externí službě (AGY/Google) a běží bez potvrzování; pouštět jen nad vlastním materiálem.
        r = subprocess.run(["agy", "--model", "gemini-4-argon", "--effort", "medium", "--dangerously-skip-permissions",
                            "--add-dir", tmp, "-p", prompt, "--output-format", "json", "--print-timeout", "600s"],
                           capture_output=True, text=True, cwd=tmp, timeout=700)
    try:
        text = json.loads(r.stdout).get("response", "")
        pole = json.loads(re.search(r"\[.*\]", text, re.S).group(0))
    except Exception as e:  # noqa: BLE001
        print(f"Argon nevrátil rámečky ({str(e)[:80]}), rozhodnou YOLO a tváře")
        return {}

    def box(b):  # [ymin,xmin,ymax,xmax] 0–1000 -> [x0,y0,x1,y1] 0–1
        return None if not b else [b[1] / 1000, b[0] / 1000, b[3] / 1000, b[2] / 1000]
    return {x["snimek"]: {"hlava": box(x.get("hlava")), "postava": box(x.get("postava")),
                          "dalsi": [box(b) for b in x.get("dalsi") or []], "vec": box(x.get("vec")),
                          "jistota": x.get("jistota")} for x in pole if x.get("snimek")}


def iou(a, b):
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    i = ix * iy
    u = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - i
    return i / u if u > 0 else 0.0


def poloha_vyrezu(cw, hlavni, ostatni):
    """Střed výřezu (0–1) šířky cw: na hlavě hlavní osoby, celá postava uvnitř, co nejméně přeříznutých."""
    hl = hlavni.get("hlava") or hlavni["postava"]
    po = hlavni["postava"] or hl
    cil = (hl[0] + hl[2]) / 2
    okraj = 0.08 * cw
    if po[2] - po[0] <= cw - 2 * okraj:  # celá postava se vejde
        lo, hi = po[2] - cw / 2 + okraj, po[0] + cw / 2 - okraj
    else:  # aspoň hlava s rezervou
        lo, hi = hl[2] - cw / 2 + okraj, hl[0] + cw / 2 - okraj
    lo, hi = max(cw / 2, lo), min(1 - cw / 2, hi)
    if lo > hi:
        return min(max(cil, cw / 2), 1 - cw / 2)
    nejlepsi, skore_min = None, None
    for x in np.linspace(lo, hi, 41):
        a, b = x - cw / 2, x + cw / 2
        rez = 0.0
        for o in ostatni:
            sirka = max(1e-6, o[2] - o[0])
            uvnitr = max(0, min(b, o[2]) - max(a, o[0])) / sirka
            if 0.12 < uvnitr < 0.88:  # člověk přeříznutý okrajem
                rez += 1 - abs(uvnitr - 0.5) * 2 + 0.5
        skore = abs(x - cil) / cw + 0.6 * rez
        if skore_min is None or skore < skore_min:
            nejlepsi, skore_min = x, skore
    return float(nejlepsi)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dilna", type=Path)
    ap.add_argument("--strih", default="strih_svisle.json")
    ap.add_argument("--prepsat", action="store_true", help="přepočítat i výřezy bez \"rucne\"")
    ap.add_argument("--bez-argonu", action="store_true")
    ap.add_argument("--bez-priblizeni", action="store_true", help="nepřibližovat dlouhé statické záběry")
    ap.add_argument("--max-priblizeni", type=float, help="strop přiblížení (výchozí podle rozlišení zdroje)")
    ap.add_argument("--min-delka-priblizeni", type=float, default=3.0)
    a = ap.parse_args()
    dilna = a.dilna.resolve()
    cesta = dilna / a.strih
    strih = json.loads(cesta.read_text(encoding="utf-8"))
    material = json.loads((dilna / "material.json").read_text(encoding="utf-8"))
    sync = json.loads((dilna / "sync.json").read_text(encoding="utf-8"))
    fmt = strih.get("format", {})
    fps = float(fmt.get("fps", 25))
    W, H = int(fmt.get("w", 1080)), int(fmt.get("h", 1920))
    vychozi_kdo = strih.get("kdo", "hlavní účinkující (zpěvák, sólista)")
    osa = Osa(strih["zvuk"], sync, material)
    klipy, _ = rozpis(strih, osa, fps)
    osa._klipy = klipy
    det = Detektor()

    strihy = {}
    for k in klipy:  # první kus každého střihu (střih může být kvůli hranicím rozdělen)
        strihy.setdefault(k["n"], {"k": k, "dur": 0.0})
        strihy[k["n"]]["dur"] += (k["f1"] - k["f0"]) / fps
    prace = []
    for n, d in sorted(strihy.items()):
        s = d["k"]["strih"]
        if s.get("rucne") or ("vyrez" in s and not a.prepsat):
            continue
        z, src, _ = zdroj_klipu(d["k"], osa, fps)
        dur = d["dur"]
        casy = [src + u * dur for u in PODILY]
        sn = [snimek(z["cesta"], t) for t in casy]
        ob = z.get("obsah")
        if ob:  # jen skutečná plocha obrazu, bez černých pruhů (souřadnice výřezu se k ní vztahují)
            sn = [None if x is None else x[int(round(ob[1] * x.shape[0])):int(round(ob[3] * x.shape[0])),
                                             int(round(ob[0] * x.shape[1])):int(round(ob[2] * x.shape[1]))] for x in sn]
        if any(x is None for x in sn):
            print(f"střih {n}: snímek nejde načíst, nechávám střed")
            continue
        prace.append({"n": n, "s": s, "z": z, "sn": sn, "kdo": s.get("kdo", vychozi_kdo), "dur": dur})

    argon = {}
    if prace and not a.bez_argonu:  # hlavní osobu určí Argon v každém z pěti okamžiků (bez záměny lidí)
        argon = argon_hlavni({f"s{p['n']}_{i}.jpg": p["sn"][i] for p in prace for i in range(len(PODILY))},
                             {f"s{p['n']}_{i}.jpg": p["kdo"] for p in prace for i in range(len(PODILY))})

    nahledy = []
    for p in prace:
        s, sn = p["s"], p["sn"]
        h, w = sn[2].shape[:2]
        zoom = max(1.0, float((s.get("vyrez") or {}).get("z", 1.0)))
        cw = min(1.0, (W / H) * (h / w) / zoom)  # šířka výřezu v podílu šířky zdroje
        osoby = None
        stopa = [None] * len(sn)
        puvod = None
        for i in range(len(sn)):
            ag = argon.get(f"s{p['n']}_{i}.jpg")
            if ag and (ag.get("postava") or ag.get("hlava")):
                hl = {"hlava": ag.get("hlava"), "postava": ag.get("postava") or ag.get("hlava")}
                stopa[i] = (hl, [b for b in ag.get("dalsi", []) if b and iou(b, hl["postava"]) < 0.5])
                puvod = f"Argon ({p['kdo']})"
        if puvod is None and not argon:  # bez Argonu: YOLO a tváře, přísné sledování stejné osoby
            osoby = [det.lide(x) for x in sn]
            if osoby[2]:
                def skore(o):
                    po = o["postava"]
                    plocha = (po[2] - po[0]) * (po[3] - po[1])
                    return plocha * (1.5 if o["hlava"] else 1.0) * max(0.3, 1 - abs((po[0] + po[2]) / 2 - 0.5) * 1.4)
                hlavni = max(osoby[2], key=skore)
                stopa[2] = (hlavni, [o["postava"] for o in osoby[2] if o is not hlavni])
                for poradi in ([3, 4], [1, 0]):
                    pred = hlavni
                    for i in poradi:
                        kand = max(osoby[i], key=lambda o: iou(o["postava"], pred["postava"]), default=None)
                        if kand and iou(kand["postava"], pred["postava"]) > 0.3:
                            stopa[i] = (kand, [o["postava"] for o in osoby[i] if o is not kand])
                            pred = kand
                        else:
                            break  # osobu jsme ztratili: dál nehádat, výřez zůstane, kde byl
                puvod = "YOLO a tváře"
        chybi = sum(1 for st in stopa if st is None)
        if chybi < len(sn):
            xs = [poloha_vyrezu(cw, *st) if st else None for st in stopa]
            znama = [i for i, x in enumerate(xs) if x is not None]  # aspoň jeden okamžik je známý
            xs = [x if x is not None else xs[min(znama, key=lambda j: abs(j - i))] for i, x in enumerate(xs)]
            # vyhladit (kamera nemá cukat), ale osoba musí zůstat ve výřezu: držet se v povoleném rozsahu
            hladke = [xs[0]] + [0.25 * xs[i - 1] + 0.5 * xs[i] + 0.25 * xs[i + 1] for i in range(1, len(xs) - 1)] + [xs[-1]]
            for i, st in enumerate(stopa):
                if st:
                    po = st[0]["postava"]
                    hl = st[0].get("hlava") or po
                    meze = (po[2] - cw / 2, po[0] + cw / 2) if po[2] - po[0] <= cw else (hl[2] - cw / 2, hl[0] + cw / 2)
                    if meze[0] <= meze[1]:
                        hladke[i] = min(max(hladke[i], meze[0]), meze[1])
            if max(hladke) - min(hladke) < 0.04:  # skoro bez pohybu: klidný výřez
                body = None
                x_static = hladke[2]
            else:
                body = [[u, round(x, 3)] for u, x in zip(PODILY, hladke)]
                x_static = hladke[0]
        else:
            x_static, body = vyrazne_misto(sn[2], sn[3]), None
            hladke = [x_static] * len(sn)
            puvod = "bez lidí: nejvýraznější místo"
        vyrez = {"x": round(x_static, 3), "y": 0.5, "z": zoom}
        if body:
            vyrez["x_body"] = body
        # Dlouhý klidný záběr: pomalé plynulé přiblížení na obličej, aby ve videu
        # nebyly dlouhé statické záběry a výsledek působil plynule
        hlavy = [st[0].get("hlava") for st in stopa[3:] if st and st[0].get("hlava")] if chybi < len(sn) else []
        klid_na_konci = not body or abs(hladke[-1] - hladke[-2]) < 0.03  # osoba se ke konci zklidní
        if klid_na_konci and hlavy and p["dur"] >= a.min_delka_priblizeni and not a.bez_priblizeni:
            hl = hlavy[-1]
            bh = min(1.0, (w / h) * (H / W))  # výška základního výřezu v podílu výšky zdroje
            z_max = a.max_priblizeni or min(2.0, max(1.12, 2.3 * h / H))
            z_cil = min(z_max, max(zoom, 0.16 * bh / max(hl[3] - hl[1], 1e-3)))
            if z_cil >= zoom + 0.06:
                ch = bh / z_cil
                vyrez["priblizeni"] = {"z": round(z_cil, 3), "x": round((hl[0] + hl[2]) / 2, 3),
                                       "y": round((hl[1] + hl[3]) / 2 + (0.5 - 0.36) * ch, 3),
                                       "od": 0.45 if body else 0.12, "do": 1.0}  # po pohybu až v druhé polovině
        s["vyrez"] = vyrez
        s["vyrez_puvod"] = puvod
        s.pop("x_konec", None)
        if 0 < chybi < len(sn):
            s["vyrez_pozor"] = (f"hlavní osoba chybí v {chybi} z {len(sn)} okamžiků (kamera ji ztratí): "
                                f"zkrátit střih nebo vzít jinou kameru")
        else:
            s.pop("vyrez_pozor", None)
        popis_pohybu = " -> ".join(f"{x:.2f}" for x in hladke) if body else f"{x_static:.2f}"
        if vyrez.get("priblizeni"):
            popis_pohybu += f", přiblížení na obličej až {vyrez['priblizeni']['z']}×"
        print(f"střih {p['n']:2d} {p['z']['id']:16s} x={popis_pohybu}  ({puvod})"
              + (f"\n          POZOR: {s['vyrez_pozor']}" if s.get("vyrez_pozor") else ""))
        radek = []
        for i in (0, 2, 4):  # náhled: začátek, střed, konec střihu s výřezem v tu chvíli (i s přiblížením)
            nahl = sn[i].copy()
            kx, ky, kz = kamera_v_case(vyrez, PODILY[i])
            bh_px = min(h, w * H / W)
            ch_px, cw_px = bh_px / kz, bh_px / kz * W / H
            x_px0 = int(min(max(0, kx * w - cw_px / 2), w - cw_px))
            y_px0 = int(min(max(0, ky * h - ch_px / 2), h - ch_px))
            cv2.rectangle(nahl, (x_px0, y_px0), (int(x_px0 + cw_px), int(y_px0 + ch_px)), (0, 200, 255), max(3, w // 200))
            if i == 0:
                cv2.putText(nahl, str(p["n"]), (20, 70), cv2.FONT_HERSHEY_SIMPLEX, 2.4, (0, 200, 255), 5)
            radek.append(cv2.resize(nahl, (400, 225)))
        nahledy.append(np.hstack(radek))

    cesta.write_text(json.dumps(strih, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Zapsáno {cesta}")
    if nahledy:
        cil = dilna / "vystup" / f"{strih.get('nazev', 'svisle')}_vyrezy.jpg"
        cil.parent.mkdir(exist_ok=True)
        cv2.imwrite(str(cil), np.vstack(nahledy))  # řádek = střih: začátek, střed, konec
        print(f"Náhled výřezů: {cil}")


if __name__ == "__main__":
    main()
