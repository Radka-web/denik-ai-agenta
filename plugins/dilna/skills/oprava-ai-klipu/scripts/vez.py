"""Skleněná věž v pozadí fotky (klip 337f6296): v originále se věž mezi snímky 32 a 52 rozpustí do oblohy.
Podklad = snímek 30 (věž ještě v plném kontrastu), billboard a lampy vymazané kopií fasády o dvě patra výš.
Každý snímek od 31: podklad posunutý pohybem billboardu (pozadí se hýbe stejně, paralaxa ~1), rozostřený
a ztlumený jako fotka v tu chvíli.
- venkovní obloha (souvislé nebe od okraje fotky) a okraje předmětů proti ní: out = C + k * (věž - nebe),
  k = podíl nebe v pixelu (lampy, rám, nohy, průsvitná křídla)
- v přechodu (31..60) navíc pixely, které jsou jen směsí věže a nebe (rozpouštějící se věž), přímo věží."""
import json
import cv2
import numpy as np

REF, SABLONA = 30, 36                 # podklad ze snímku 30; pohyb billboardu měřený od šablony ve snímku 36
PRECHOD_PLNY, PRECHOD_KONEC = 52, 60
FOTO0 = (348, 141, 922, 473)          # fotka ve snímku 0 (souřadnice karty)
IKONA0 = (872, 432, 912, 462)         # ikona zvuku přehrávače, zůstává z originálu
BB_POLY = [[440, 199], [812, 230], [818, 440], [398, 440], [398, 378], [440, 378]]   # snímek 36 (horní hrana změřená)
LAMPY = [(505, 166, 538, 210), (585, 182, 612, 214), (660, 185, 690, 218), (735, 190, 768, 224), (424, 210, 450, 236), (606, 430, 658, 482)]
ELL = lambda k: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))


def lum(c):
    return c[..., 0] * 0.114 + c[..., 1] * 0.587 + c[..., 2] * 0.299


def pres(M1, M0):
    """Podobnost M1 ∘ M0^-1 (obě 2x3)."""
    A = np.vstack([M1, [0, 0, 1]]) @ np.linalg.inv(np.vstack([M0, [0, 0, 1]]))
    return A[:2]


LAMPY_ZDROJ = 56                       # tady už věž zmizela a lampy jsou proti čisté obloze
REKLAMA_REF = (829, 322, 923, 432)     # obrazovka s ženou na věži ve snímku REF: z podkladu pryč (v originále zhasne)
DOMY_ZDROJ, DOMY_OD, DOMY_PLNE = 62, 40, 56   # bílé domy vpravo: obrys ze snímku 62, roztmívání 40 -> 56
FOTO_REF = (349, 142, 921, 472)        # vnitřek fotky ve snímku REF (okraj karty do podkladu nesmí)


class Vez:
    def __init__(self, snimek_ref, pohyb_billboard, parametry, snimek_lampy=None, snimek_domy=None):
        mer = json.load(open(pohyb_billboard))
        self.ui = parametry["M"]
        self.sig, self.a, self.b = parametry["sigma"], parametry["a"], parametry["b"]
        self.ts = np.array(sorted(int(k) for k in mer))
        self.par = np.array([[mer[str(t)]["s"], np.arctan2(mer[str(t)]["M"][1][0], mer[str(t)]["M"][0][0]),
                              mer[str(t)]["M"][0][2], mer[str(t)]["M"][1][2]] for t in self.ts])
        self.wts = np.sqrt([mer[str(t)]["inl"] for t in self.ts])
        self.M_ref = self._sablona(REF)
        # masky billboardu a lamp v souřadnicích snímku REF
        bb36 = np.zeros((720, 1280), np.float32)
        cv2.fillPoly(bb36, [np.array(BB_POLY, np.int32)], 1.0)
        for x0, y0, x1, y1 in LAMPY:
            bb36[y0:y1, x0:x1] = 1.0
        Minv = pres(np.array([[1, 0, 0], [0, 1, 0]], float), self.M_ref)
        self.bb = cv2.warpAffine(bb36, Minv, (1280, 720), flags=cv2.INTER_LINEAR)
        telo36 = np.zeros((720, 1280), np.float32)  # jen tělo billboardu (bez lamp) pro přechod
        cv2.fillPoly(telo36, [np.array(BB_POLY, np.int32)], 1.0)
        self.telo = cv2.warpAffine(telo36, Minv, (1280, 720), flags=cv2.INTER_LINEAR)
        lampy36 = np.zeros((720, 1280), np.float32)
        for x0, y0, x1, y1 in LAMPY:
            lampy36[y0:y1, x0:x1] = 1.0
        self.lampy = cv2.warpAffine(lampy36, Minv, (1280, 720), flags=cv2.INTER_LINEAR)
        dira = cv2.dilate((self.bb > 0.5).astype(np.uint8), np.ones((7, 7), np.uint8))
        fx0, fy0, fx1, fy1 = FOTO_REF
        vnitrek = snimek_ref[fy0:fy1, fx0:fx1]
        ref = cv2.copyMakeBorder(vnitrek, fy0, 720 - fy1, fx0, 1280 - fx1, cv2.BORDER_REPLICATE).astype(np.float32)
        # reklama: kus fasády o 112 px výš (jedna souvislá kopie bez opakování), švy nahoře a vlevo rozmazané
        x0, y0, x1, y1 = REKLAMA_REF
        x0, y0, x1, y1 = x0 - 3, y0 - 3, min(x1 + 3, 1280), y1 + 3
        puvodni = ref.copy()
        ref[y0:y1, x0:x1] = puvodni[y0 - 112:y1 - 112, x0:x1]
        for k in range(12):
            w = (k + 1) / 13.0
            ref[y0 + k, x0:x1] = (1 - w) * puvodni[y0 - 1 - k, x0:x1] + w * ref[y0 + k, x0:x1]
        for k in range(6):
            w = (k + 1) / 7.0
            ref[y0:y1, x0 + k] = (1 - w) * ref[y0:y1, x0 - 1] + w * ref[y0:y1, x0 + k]
        self.P = self._podklad(ref, dira.astype(bool))
        # krytí lamp ze snímku LAMPY_ZDROJ (proti obloze): podíl tmy mezi oblohou a jádrem lampy v okénku každé lampy
        self.lampy_alfa = None
        if snimek_lampy is not None:
            M56 = self._sablona(LAMPY_ZDROJ)
            Ll = lum(snimek_lampy.astype(np.float32))
            alfa = np.zeros((720, 1280), np.float32)
            for x0, y0, x1, y1 in LAMPY[:5]:
                q = (M56[:, :2] @ np.array([[x0, y0], [x1, y1]], float).T).T + M56[:, 2]
                X0, Y0, X1, Y1 = int(q[0, 0]) - 6, int(q[0, 1]) - 6, int(q[1, 0]) + 6, int(q[1, 1]) + 6
                box = Ll[Y0:Y1, X0:X1]
                ls, lo = np.percentile(box, 90), box.min()
                alfa[Y0:Y1, X0:X1] = np.clip((ls - box) / max(ls - lo, 20.0) * 1.4, 0, 1) * (box < ls - 6)
            self.lampy_alfa = alfa
        # bílé domy vpravo (snímek DOMY_ZDROJ, tam už jsou celé a proti obloze): obraz + krytí podle barvy
        self.domy = None
        if snimek_domy is not None:
            D = snimek_domy.astype(np.float32)
            Ld = lum(D)
            Md = self._sablona(DOMY_ZDROJ)
            bbd = cv2.warpAffine(cv2.dilate((bb36 > 0.5).astype(np.uint8), np.ones((9, 9), np.uint8)), Md, (1280, 720), flags=cv2.INTER_NEAREST)
            q = (Md[:, :2] @ np.array([[818, 140], [960, 480]], float).T).T + Md[:, 2]   # vpravo od billboardu
            oblast = np.zeros((720, 1280), np.float32)
            oblast[int(q[0, 1]):int(q[1, 1]), int(q[0, 0]):] = 1
            oblast *= (1 - bbd)
            # nebe ve snímku 62: B-R kolem 16-18, jas ~221, hladké; zdi B-R -15..-3 a tmavší, stromy zelené
            br = cv2.GaussianBlur(D[..., 0] - D[..., 2], (0, 0), 1.0)
            a_nebe = np.clip(np.minimum(br / 16.0, (Ld - 150) / 50.0), 0, 1)
            kryti_cele = cv2.GaussianBlur(np.clip((1 - a_nebe - 0.1) / 0.8, 0, 1), (0, 0), 0.7)
            kryti = kryti_cele * oblast
            jiste = (a_nebe > 0.95).astype(np.float32)
            num, den = cv2.GaussianBlur(D * jiste[..., None], (0, 0), 8), cv2.GaussianBlur(jiste, (0, 0), 8)[..., None]
            num2, den2 = cv2.GaussianBlur(D * jiste[..., None], (0, 0), 30), cv2.GaussianBlur(jiste, (0, 0), 30)[..., None]
            S62 = np.where(den > 0.05, num / np.maximum(den, 1e-3), num2 / np.maximum(den2, 1e-3))
            # tuhá oblast: domy + 15 px okolo (jen vpravo od billboardu), měkký okraj
            tuha = cv2.GaussianBlur(cv2.dilate((kryti > 0.3).astype(np.uint8), ELL(31)).astype(np.float32) * oblast, (0, 0), 3.0)
            self.domy = (D, kryti, S62, 1 - kryti_cele, tuha)   # podíl nebe přes celý snímek (žádný šev na hranici oblasti)
        self.foto = np.zeros((720, 1280), np.float32)
        self.foto[FOTO0[1]:FOTO0[3], FOTO0[0]:FOTO0[2]] = 1
        self.foto[IKONA0[1]:IKONA0[3], IKONA0[0]:IKONA0[2]] = 0
        self.hrana_ref = (Minv[:, :2] @ np.array([BB_POLY[0], BB_POLY[1]], float).T).T + Minv[:, 2]

    @staticmethod
    def _podklad(P, dira):
        """Díry odshora dolů kopií z řádku o 32 px výš (16 px u horního okraje fotky)."""
        P = P.copy()
        top = FOTO0[1] + 1
        for y in range(top, 720):
            xs = np.where(dira[y])[0]
            if len(xs):
                d = 32 if y - 32 >= top else 16
                P[y, xs] = P[y - d, xs]
        return np.clip(P, 0, 255)

    def _sablona(self, t):
        """Vyhlazený pohyb billboardu 36 -> t (klouzavý polynom 2. řádu, ±12 snímků, váhy podle inlierů)."""
        sel = np.abs(self.ts - t) <= 12
        if sel.sum() < 6:
            sel = np.argsort(np.abs(self.ts - t))[:8]
        s, r, tx, ty = [np.polyfit(self.ts[sel] - t, self.par[sel, j], 2, w=self.wts[sel])[-1] for j in range(4)]
        return np.array([[s * np.cos(r), -s * np.sin(r), tx], [s * np.sin(r), s * np.cos(r), ty]])

    def billboard(self, t):
        return pres(self._sablona(t), self.M_ref)

    def slozit(self, t, C, vrat_k=False):
        if t <= REF:
            return (C, None) if vrat_k else C
        Mb = self.billboard(t)
        F = cv2.erode(cv2.warpAffine(self.foto, np.array(self.ui[t]), (1280, 720), flags=cv2.INTER_NEAREST), np.ones((3, 3), np.uint8))
        P = cv2.warpAffine(self.P, Mb, (1280, 720), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        ds = np.sqrt(max(0.0, self.sig[t] ** 2 - self.sig[REF] ** 2))
        if ds > 0.05:
            P = cv2.GaussianBlur(P, (0, 0), ds)
        P = (self.a[t] / self.a[REF]) * (P - self.b[REF]) + self.b[t]
        Bm = cv2.warpAffine(self.bb, Mb, (1280, 720), flags=cv2.INTER_LINEAR)
        L = lum(C)
        # jisté nebe: jasné, namodralé, hladké, souvislé s okrajem fotky (plátno billboardu tak vypadne)
        jas = np.clip((L - 158) / 30.0, 0, 1)
        modr = np.clip(((C[..., 0] - C[..., 2]) + 6) / 14.0, 0, 1)
        sd = np.sqrt(np.maximum(cv2.blur(L * L, (7, 7)) - cv2.blur(L, (7, 7)) ** 2, 0))
        hlad = np.clip((9 - sd) / 5.0, 0, 1)
        k = cv2.morphologyEx(jas * modr * hlad * F, cv2.MORPH_CLOSE, ELL(5))
        fy, fx = np.where(F > 0)
        fx0, fx1, fy0, fy1 = fx.min(), fx.max() + 1, fy.min(), fy.max() + 1
        n, lab = cv2.connectedComponents((k > 0.5).astype(np.uint8))
        # pás u okraje fotky (horní řádky bývají ještě bílý okraj karty)
        okraj = np.unique(np.concatenate([lab[fy0 + 1:fy0 + 8, fx0:fx1].ravel(), lab[fy0:fy1, fx0 + 1:fx0 + 8].ravel(), lab[fy0:fy1, fx1 - 8:fx1 - 1].ravel()]))
        venku = np.isin(lab, okraj[okraj > 0]).astype(np.float32)
        jiste = (k * venku > 0.8).astype(np.float32)
        # odhad čistého nebe v každém pixelu (hladké doplnění z jistého nebe, jinak medián jistého nebe)
        num, den = cv2.GaussianBlur(C * jiste[..., None], (0, 0), 6), cv2.GaussianBlur(jiste, (0, 0), 6)[..., None]
        num2, den2 = cv2.GaussianBlur(C * jiste[..., None], (0, 0), 20), cv2.GaussianBlur(jiste, (0, 0), 20)[..., None]
        glob = np.median(C[jiste > 0], axis=0) if jiste.sum() > 500 else np.array([235.0, 222.0, 205.0])
        S = np.where(den > 0.05, num / np.maximum(den, 1e-3), np.where(den2 > 0.02, num2 / np.maximum(den2, 1e-3), glob))
        Ls = lum(S)
        # pás kolem jistého nebe: tmavší pixely = směs nebe a předmětu (lampa, rám, noha) -> podíl nebe z jasu
        pas = cv2.dilate(jiste.astype(np.uint8), ELL(23)).astype(np.float32) * (1 - jiste) * (den2[..., 0] > 0.02)
        Lobj = cv2.erode(L, ELL(15))
        a_tmave = np.clip((L - Lobj) / np.maximum(Ls - Lobj, 25.0), 0, 1) * (L < Ls - 3)
        # průsvitná křídla nad billboardem: podobnost s nebem
        p = (Mb[:, :2] @ self.hrana_ref.T).T + Mb[:, 2]
        yy, xx = np.mgrid[0:720, 0:1280]
        hrana = p[0, 1] + (xx - p[0, 0]) * (p[1, 1] - p[0, 1]) / (p[1, 0] - p[0, 0])
        nahore = (yy < hrana - 4) * (den2[..., 0] > 0.02)
        a_svetle = np.clip(1 - np.abs(C - S).max(axis=2) / 70.0, 0, 1) * np.clip((L - 110) / 30.0, 0, 1) * (L >= Ls - 3)
        # barevná kontrola: směs nebe a neutrálního předmětu má modrou složku úměrnou podílu nebe (bílé zdi ne)
        a_barva = np.clip((C[..., 0] - C[..., 2]) / np.maximum(S[..., 0] - S[..., 2], 10.0) + 0.15, 0, 1)
        a_pas = np.minimum(np.where(L < Ls - 3, a_tmave, a_svetle), a_barva) * np.maximum(pas, nahore)
        kk = np.maximum(jiste, a_pas) * (1 - np.clip(Bm - 0.5, 0, 1) * (1 - nahore)) * F
        Dm = None
        if self.domy is not None:
            M62 = pres(self._sablona(t), self._sablona(DOMY_ZDROJ))
            Dm = cv2.warpAffine(self.domy[1], M62, (1280, 720), flags=cv2.INTER_LINEAR)

        kk = cv2.GaussianBlur(kk, (0, 0), 0.6) * F
        out = C + kk[..., None] * (P - S)
        km = None
        if t < PRECHOD_KONEC:
            # přechod: pixel = beta * věž + (1 - beta) * nebe -> nahradit věží
            w = 1.0 if t <= PRECHOD_PLNY else (PRECHOD_KONEC - t) / float(PRECHOD_KONEC - PRECHOD_PLNY)
            d = P - S
            dd = (d * d).sum(axis=2)
            beta = np.clip(((C - S) * d).sum(axis=2) / np.maximum(dd, 1.0), 0, 1) * (dd > 100)
            r = np.abs(C - (S + beta[..., None] * d)).max(axis=2)
            km = np.clip(1 - (r - 10) / 14.0, 0, 1)
            km = cv2.morphologyEx(km, cv2.MORPH_OPEN, ELL(3))
            Tm = cv2.warpAffine(self.telo, Mb, (1280, 720), flags=cv2.INTER_LINEAR)
            bbd = cv2.dilate((Tm > 0.3).astype(np.uint8), ELL(5)).astype(np.float32)
            km = cv2.GaussianBlur(km * (1 - bbd) * F, (0, 0), 0.8) * F * w
            out = km[..., None] * P + (1 - km[..., None]) * out
            if self.lampy_alfa is not None:
                # lampy přes věž: krytí z čistého snímku posunuté pohybem billboardu
                al = cv2.warpAffine(self.lampy_alfa, pres(self._sablona(t), self._sablona(LAMPY_ZDROJ)), (1280, 720), flags=cv2.INTER_LINEAR)
                al = (al * w)[..., None]
                out = al * C + (1 - al) * out
        if Dm is not None and t > DOMY_OD:
            # domy tuze ze snímku 62 (posunuté pohybem, rozostřené a ztlumené jako originál v čase t);
            # jejich obloha -> věž stejným vzorcem C + k (P - S); od 40 do 56 se roztmívají jako celek
            D62, kryti, S62, k62, tuha = self.domy
            wr = lambda img, br=cv2.BORDER_REPLICATE: cv2.warpAffine(img, M62, (1280, 720), flags=cv2.INTER_LINEAR, borderMode=br)
            Bt, St = wr(D62), wr(S62)
            ds = np.sqrt(max(0.0, self.sig[t] ** 2 - self.sig[DOMY_ZDROJ] ** 2))
            if ds > 0.05:
                Bt, St = cv2.GaussianBlur(Bt, (0, 0), ds), cv2.GaussianBlur(St, (0, 0), ds)
            ga, gb = self.a[t] / self.a[DOMY_ZDROJ], self.b[t] - self.a[t] / self.a[DOMY_ZDROJ] * self.b[DOMY_ZDROJ]
            Bt, St = ga * Bt + gb, ga * St + gb
            kt = wr(k62, cv2.BORDER_CONSTANT)
            tuhy = Bt + kt[..., None] * (P - St)
            # popředí, které ve snímku 62 nebylo (nohy komára): výrazně tmavší než tuhý obraz -> z originálu
            pop = (cv2.GaussianBlur(lum(tuhy) - L, (0, 0), 1.0) > 40).astype(np.uint8)
            pop = cv2.GaussianBlur(cv2.dilate(pop, ELL(5)).astype(np.float32), (0, 0), 1.0)
            u = np.clip((t - DOMY_OD) / float(DOMY_PLNE - DOMY_OD), 0, 1)
            f = u * u * (3 - 2 * u)
            Rt = wr(tuha, cv2.BORDER_CONSTANT)
            a = (f * Rt * (1 - pop) * F)[..., None]
            out = a * tuhy + (1 - a) * out
        return (out, np.maximum(kk, km if km is not None else 0)) if vrat_k else out
