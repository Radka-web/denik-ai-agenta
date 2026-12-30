---
name: oprava-ai-klipu
description: |
  Oprava hotového AI videoklipu (Gemini/Veo, 720p, 10 s) s pohybem kamery a objektem, který přes obraz létá:
  (1) náhrada nesmyslných textů v napodobeném UI (FB příspěvek, komentáře, tlačítka) češtinou se stejným
  písmem, rozostřením a stínem; (2) světlejší šedá kolem karty bez poškození křídel, nohou a stínu;
  (3) vrácení pozadí, které Gemini v půlce klipu rozpustí (věž za billboardem); (4) zastavení vlnění objektů,
  které Gemini roztmívá nebo kreslí neklidně (domy). Použij, když autorka pošle gemini_generated_video_*.mp4
  nebo když klip generuji sám přes Gemini Omni API (omni_klip.py), a když chce „opravit text/písmo“, „dát datum“, „světlejší šedou“, „nechat tam budovu“, „domy se vlní“.
  Také: texty v klipu, kde stránka jede a přes komentář leze postava (i na výšku); „dej tam můj hlas“ (klon
  vlastního hlasu z ElevenLabs místo hlasu Gemini); celá věta nově (např. „Deník éjáj agenta“); střih bez švu;
  postava dvakrát („vymaž mě z horního obrázku“, „problik“) a „abych měla svůj obličej“ / „aby se mi víc podobala“.
author: Datel
version: 1.3.0
date: 2026-10-28
---

# Oprava AI klipu (Gemini/Veo)

Skripty jsou ukázka z opravy konkrétních klipů, souřadnice a časy patří těm klipům a musíš si je změřit na svém. Postup
slouží k opravě vlastních klipů, ne k výrobě falešných příspěvků cizích lidí.

Ověřeno na třech klipech 19.–20. 10. 2026 (337f6296, 739e563e, 03278571). Skripty jsou v `scripts/` tohoto skillu.
Souvisí: `video-etapy` (brány, `_navrh`). Statické překryvy a formát 4:5 tenhle skill neřeší.

Konstanty oblastí ve skriptech (`IMG0` v analyza.py, `HX0..` a `rohy` v parametry.py, `PRVKY` ve fit_fonty.py,
oblasti v kontrola.py, polygony ve vez.py) patří klipu 337f6296. Pro nový klip je přeměřit z pixelových výřezů;
ukázky nastavení pro dvě různá rozložení jsou v `priklady/`.

## Pravidla
- Originál se nepřepisuje; výstup `<jméno>_navrh.mp4` vedle, varianty k porovnání pod vlastním
  jménem (`_bez_veze`, `_navrh_texty`). Cizí `_navrh` z jiné session nepřepisovat.
- Text příspěvku a komentářů jen od autorky nebo na její výslovnou žádost.
- Vlastní venv (OpenCV 5, PIL s raqm), skripty spouštět `python -I`.
- Hotovo říká autorka; hlásit, co prošlo kontrolou, a kam se má podívat.

## Postup
1. **Průzkum.** ffprobe; mozaika `select=not(mod(n\,24)),tile=4x3`; plné snímky 0 / 9 / 9.95. Najít, co se hýbe:
   kamera (zoom karty ~4 %), fotka v kartě (zoom až 27 %), komár, rozostření a závoj na konci.
2. **Pohyb karty** (`analyza.py`): SIFT na UI mimo fotku proti snímku 0, `estimateAffinePartial2D` RANSAC 1 px.
   **Vzhled** (`parametry.py`): vyhlazená podobnost (polynom nebo klouzavý polynom, když kamera stojí),
   po snímcích sigma rozostření + zisk/posun jasu (a, b) z hlavičky. Na konci klipu a ~0,8, b ~+50, sigma ~1,2.
3. **Písmo** (`fit_fonty.py`): Segoe UI regular/semibold/bold z `/mnt/c/Windows/Fonts`, šablona ve 4×
   nadvzorkování, `matchTemplate` přes velikost × sigma. Kandidáty vykreslit vedle originálu a vybrat okem
   (fit sám někdy zvolí silnější řez).
4. **Podklad** (`podklad.py` + `texty.json`): snímek 0 se smazanými texty (pozadí = medián okolního rámečku)
   a nově vykreslenými. Umí: zarovnání vpravo (`x_vpravo`), více segmentů v řádku (hashtag modře),
   smajlík vyříznutý z videa (`emoji_z`, i z jiného klipu `emoji_zdroj`), přesun smajlíků za text (`presun`),
   bublinu komentáře zkrácenou na šířku i výšku (`bublina`, `posun_dolu`) s odznakem reakcí.
   Režim `"rezim": "vymazat"` pro hlavičku, do které zasahují křídla.
5. **Render** (`render.py`): podklad posunutý kamerou, rozostřený a ztlumený (a, b); stín z poměru jasu na čistém
   pozadí; komár z originálu = maska, kde je rozdíl vidět i po rozmazání (sigma 4) **a** je větší než při posunu
   o 1 px; modré a žluté pixely (odznak 👍, smajlíky) do masky komára nepatří.
6. **Světlejší šedá** (`sede.json`: vnitřek karty, stará šeda 166/167, nová BGR 247,244,242, `zachovat` posuvník):
   světlé pixely podle krytí, tmavé = stín poměrem jasu, tenké nohy beze změny.
7. **Vrácené pozadí** (`vez.py`, zapne se souborem `vez.json`): podklad = poslední snímek PŘED rozpouštěním
   (změřit kontrast oblasti po snímcích), zakryté části = kopie fasády o 2 patra výš, pohyb = SIFT na pevném
   objektu (billboard), paralaxu ověřit na vzdáleném pozadí. Vkládá se jen do venkovní oblohy: out = C + k·(P − S).
   V přechodu pixel = směs věž/nebe → přímo podklad. Lampy před tmavým sklem = krytí ze snímku, kde už jsou proti obloze.
8. **Tuhá vrstva** (v `vez.py`, `DOMY_*`): objekt, který Gemini roztmívá (domy), vzít celý z čistého snímku,
   krytí podle barvy proti obloze, posouvat pohybem, roztmívat jako celek, nohy komára přes něj z originálu.
9. **Zvuk** `-map 0:v -map 1:a -c copy` z určeného souboru. Shodu ověřit `ffmpeg -map 0:a -f md5 -`.

## Klip z Gemini Omni přes API (ověřeno 21. 10. 2026)
- **Generování:** `scripts/omni_klip.py obrazek.jpg prompt.txt vystup.mp4 "účel"` (model `gemini-omni-1.1-flash`,
  klíč z proměnné prostředí `GEMINI_API_KEY`, 10 s 720p 24 fps se zvukem, ~1,02 USD, 35–45 s, bez viditelného vodoznaku,
  útrata do `gemini_utrata.jsonl` v aktuální složce, jinou cestu určí proměnná `GEMINI_UTRATA`). **Každé volání jen na
  výslovné ano autorky**, bez opakování při chybě.
  Výchozí obrázek = první snímek, prompt anglicky, „single continuous shot“, texty vypsat v uvozovkách, zvuk popsat.
- **Omni překreslí i první snímek:** rozložení drží na 0,1 px, ale drobné české texty poškodí hned od snímku 0
  (Sdílet → Sollet, fakt → lakt, líbí → libi, chvíli → chvili). Oprava bez napodobování písma:
  `podklad_z_obrazku.py` vezme rámečky textů z výchozího obrázku (vyrovnání SIFT, tón dorovnaný na prstenec,
  prolnutí 2 px) a dál `parametry.py` → `render.py` jako u Gemini klipů.
- **Statická kamera** (`priklady/prompt_omni_staticka_kamera.txt`, „locked-off static camera…“): rozhraní stojí
  na 0,03 px, oprava je jednoduchá a čistá. 3D efekt je menší než s přibližující kamerou.
- **Přibližující kamera:** Omni roztahuje fotku a spodní blok rozhraní (reakce, tlačítka, komentář) jede až o 20 px
  jinak než hlavička → zdvojené texty. `rozjezd.py` ukáže odchylku každého rámečku, `posun_skupin.py` zapíše posun
  spodního bloku po snímcích do `parametry.json` a render ho použije pro rámečky mimo hlavičku.

## Pasti (každá stála hodinu)
- **Převod RGB tam a zpět posouvá barvy celého snímku** (Y −1,2, U/V −0,7) i s výslovnou maticí. Skládat ve YUV:
  původní roviny + jen rozdíl (BT.601 omezený rozsah, chroma průměr 2×2). Pak se mimo úpravy liší jen šum x264.
- **Gemini písmena překresluje** (posun ±1 px, jiný tvar), takže maska z prostého rozdílu bere písmena jako komára.
  Pomůže rozdíl tolerantní k posunu o 1 px a rozdíl po rozmazání.
- **Polygon objektu odměřený okem byl o 8 px vedle.** Hranu ověřit detekcí (sloupcový gradient + RANSAC přímka).
- **Horní řádek fotky je ještě bílý okraj karty.** Test „souvislé s okrajem“ dělat pásem 7 px, jinak jedno křídlo
  odřízne oblohu a věž na snímek probleskne.
- **Telea inpaint dává šmouhu**, kterou zoom odhalí. Kopie o 32 px dělá pruhy, zrcadlo „ornament“. Funguje jedna
  souvislá kopie z dálky (112 px) s rozmazaným švem.
- **Krytí počítat přes celý snímek**, oblastí omezit až vrstvu. Jinak na hranici oblasti vznikne tmavá čára.
- **Když Gemini ve stejném místě jeden objekt rozpouští a druhý roztmívá** (reklama → domy), náhrada po pixelech
  dělá vlnu. Řešení je tuhá vrstva nového objektu.
- **x264 rozhoduje podle budoucích snímků**, takže změna na konci mění šum i na začátku. Porovnávat průměrem
  a percentily, ne maximem.
- **Klip může mít víc rozpouštění** (věž, reklama, domy); každé změřit po snímcích, ne odhadem z mozaiky.
- **Chybná shoda SIFT v jednom snímku** (např. svislý posun −32 místo −47 px) zkřiví vyhlazení okolí. `parametry.py`
  vyřadí měření, kde je roh karty o víc než 3 px od klouzavého mediánu; při silném přiblížení měří jen viditelnou
  část hlavičky a render přeskočí rámečky, které kamera vysunula z obrazu.

## Ověření (před předáním)
- Mimo upravené oblasti proti originálu jen šum: průměr ~0,4–0,6, p99.9 ≤ 13.
- Časové pásy oblastí (`kontrola.py`): text drží s kamerou a rozostřuje se s kartou.
- Neklid: časová směrodatná odchylka po kompenzaci pohybu (teplotní mapa); kymograf sloupce přes objekt
  (rovné čáry = klid). Okraj fotky se hýbe s kartou, ne se scénou, takže v mapě svítí vždy.
- Blikání: rozdíl sousedních snímků po kompenzaci; skoky mimo mávání křídel = chyba masky.
- Přechody prohlédnout po 2–3 snímcích zblízka (lampy, hrany, objevující se objekty).
- Zvuk: md5 dekódovaných vzorků proti zdroji.

## Texty, když stránka jede a přes komentář leze postava (24. 10. 2026, d9977c93 a 6414dad4)
Skripty `scripts/skok/` (návod k d9977c93 v `README_d9977c93.md`; `*_karta.py` = klip na výšku 720×1280).
- Reference = snímek, kde jsou texty čisté a bez postavy, klidně pozdě v klipu. Vetřelce v referenci (hlava, prsty
  na okraji bubliny) vyčistit profilem sloupce z čistého místa, jinak je maska postavy nepozná a texty přes ně prosvitnou.
- Pohyb: SIFT zvlášť po částech (`pohyb_bloky.py`, `pohyb_karta.py`); tuhá stránka = jedna dráha. Když se karta
  zvětšuje, vyhlazovat polohy dvou bodů karty, ne měřítko a posun zvlášť (`parametry_karta.py`). Zbytkový posun po
  oblastech doměřit ECC (`zpresneni.py`): spodní řádek karty ujíždí až o 2 px a jinak zůstanou zbytky starých číslic.
- Maska postavy (`render_karta.py`): okolí těla 35 px, tenké silné tahy bez otevření, průsvitné konce vlasů podle teplé
  barvy, v místě starých smajlíků bez oranžových pixelů. Konce vlasů přes staré písmo zůstanou zubaté, nejdou oddělit.
- Delší český popisek: ikony posunout se zachovanými mezerami (`podklad_stranka.py`). Text komentáře volit tak,
  aby vyplnil bublinu jako originál, pak se bublina, odznak ani tečky nehýbou (`podklad_karta.py`). Smajlík vyříznout
  těsně podle barevných pixelů a jen z řádku textu, jinak se přiveze kus odznaku.
- `-shortest` s kopírovaným zvukem uřízne konec videa (252 místo 255 snímků): nepoužívat, kontrolovat `nb_frames`.

## Vlastní hlas do klipu (ElevenLabs, 24. 10. 2026)
Skripty `scripts/hlas/` čtou klíč z proměnné prostředí: `ELEVENLABS_API_KEY` (účet `hlavni`), `ELEVENLABS_API_KEY_2`
(účet `druhy`, druhý účet ElevenLabs, nepovinný). Klíč nikdy nevypisovat. `<VOICE_ID>` = ID klonu vlastního hlasu,
vypíše ho `el.py hlasy`.
- **Výměna hlasu, schválený postup:** `el.py prevod druhy <VOICE_ID> vstup_mono48k.wav prevod.wav wav_48000
  eleven_multilingual_sts_v2 "" true` (celý původní zvuk, vyčištění pozadí v ElevenLabs, výchozí nastavení klonu), pak
  `mix_klon.py puvodni_stereo48k.wav vstup_mono48k.wav prevod.wav mix.wav "od-do"` (původní stopa celá, jen kde zní
  převod, ztlumená o 35 dB), mux `-c:v copy`. Cena 100 kreditů za 10 s.
- Neosvědčilo se: Voice Isolator s vyřezáváním hlasu maskou ve STFT a lepení kousků TTS do převodu. Převod drží
  výslovnost originálu: co Gemini zamumlá („AI“), zamumlá i klon. Některý klon komolí „mrk“ (mrkněte → metněte),
  jiný klon téhož hlasu ne.
- **Celá věta nově:** `tts.py "text" veta.wav <VOICE_ID> ELEVENLABS_API_KEY_2` (SPEED, SEED v prostředí) a
  `nova_veta.py zdroj.mp4 veta.wav T0 vystup.mp4` (řeč Gemini ztlumená o 35 dB, nová věta od T0, delší konec = zastavený
  poslední snímek s přiblížením 3,5 %, EXTRA_DB doladí hlasitost). Konstanty úseku řeči v hlavičce skriptu přeměřit.
  „AI“ čte TTS vždy rychle (tempo, `<break>`, velká písmena ani semínka nepomohou); použitý zápis: „éjáj“.
  Rty pak přesně nesedí, Gemini v obraze mluví svou větu.
- Kontrola: Whisper jen na výřezu s řečí (na klipu s dlouhým tichem halucinuje) a bez initial_prompt; hlasitost
  ebur128 proti originálu; obraz `-f md5` beze změny.

## Střih bez švu (24. 10. 2026)
- Zdvojený pozdrav nestříhat uprostřed záběru, mezisnímek ani prolnutí se neosvědčily. Vzít celou jednu větu z jednoho
  záběru, střih dát do zavřené pusy a ticha (d9977c93: snímek 408), obraz i zvuk ze stejného místa.
- U dvou možných švů nejdřív ukázat snímek a zeptat se, který je myšlený.

## Postava: dvojnice a vlastní obličej (24. 10. 2026, klipy 035932 a 035835)
Skripty `scripts/postava/` (postup, pasti a čísla ověření v `README_postava.md`).
- Výměna obličeje modelem (FaceFusion inswapper/hyperswap) se neosvědčila: podoba neseděla, obrys hlavy a doplňky zůstanou z klipu.
  Vadný úsek nevystřihovat: zachovat celé video a chybu opravit, např. dokreslit nohy.
- Osvědčené dělení práce: agent složí první snímek (`slozit_prvni_snimek.py`, hlavička a lišta = pixely ze screenshotu
  vlastního příspěvku na FB), autorka z něj generuje v chatu s Argonem, agent opraví, co model pokazí. Argon přes API
  vrací jen text; video je Omni (`omni_klip.py --pomer 9:16 --konec posledni.jpg` = první a poslední snímek; délka
  vždy 10 s; nahrané video Google v EHP upravit nedovolí).
- **Dvojnice** (postava už sedí dole a nahoře v příspěvku zůstala kolena a ruce): mazat od prvního snímku, kde je
  kterákoli část těla na dvou místech (divák to vidí jako „problik“), náběh 3 snímky. Deska = tatáž fotka bez postavy (AGY)
  namapovaná přes první snímek (`transformace_ui.py`) s posunem stránky po snímcích; barvy jen průměr a rozptyl,
  zisk 0,8–1,25. Prsty na liště zakryje bílá lišty až k okraji karty, nehet u písma klíč R − B > 15 (`vymaz_dvojnice.py`).
- **Vlastní obličej** v úseku, kde hlava skoro stojí: podle referenční fotky člověka, který s tím souhlasí. Fotka
  napasovaná podobností podle bodů YuNet (oči, nos, koutky úst), elipsa od obočí po bradu, barvy v Lab, prolnutí zpět
  (`vlastni_oblicej.py`). Vlasy a obrys hlavy zůstávají z klipu, proto obličej drží s pohybem a netřese se.

## Porada v OBS: dlaždice „mluví“ a „poslouchá“ (7. 12. 2026, Luboš)
Pomocné skripty (nejsou součástí skillu): `spoj.py` (záběr, rohy, zuby), `smycky.py` (smyčky), `nasad_lubos.py`
a `nacti_skript.py` (nasazení), `okno_obs.py` (snímek zakrytého okna OBS).
- Gemini poslech k mluvící dlaždici 576×392 jen kamerou: měřítko a posun bez otočení podle hlavy a ramen (NCC přes
  řadu měřítek). Vzdálenost očí z YuNet klame (úsměv a přimhouření −5 %); kontrola = výška tváře a výška očí v mediánu.
- Gemini kreslí do obrazu tmavé zuby rámečku vstupní dlaždice. Po zarovnání podle hlavy vykouknou v rozích:
  zaplnit zrcadlem obsahu v řádku (masku zubu rozšířit o 3 px, jinak zůstane tmavý lem), pak oblé rohy z mluvícího videa.
- Smyčka, když konec a začátek nesedí (hlava o 11 px jinde): tam a zpátky s otočkou v nejklidnějším snímku
  (rychlost hlavy + změna úst). Poslech: dvě klidná kola bez hrnku a jedno s kávou („napije se jednou za tři smyčky“).
- Skript OBS, který přepíná dlaždice (`Mluvci.lua`), upravují i Astra a AGY: před zápisem ověřit, že jejich tah neběží,
  měnit jen svůj řádek, zálohu do pracovní složky. Nové video pod novým jménem (starý soubor má OBS otevřený). Načtení:
  Nástroje → Skripty (`nacti_skript.py`, OBS na vteřinu vyskočí). Důkaz: log OBS (`Media Source '…': input:`) a snímek
  okna přes PrintWindow. Když OBS nahrává (červená tečka ve stavovém řádku), upozornit na to.
