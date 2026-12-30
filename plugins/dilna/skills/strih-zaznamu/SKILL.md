---
name: strih-zaznamu
description: "Střih ze skutečných natočených záběrů (koncert, galavečer, akce; víc kamer a zvuk z pultu) na prezentační video 16:9, typicky 4 minuty, a verzi 9:16 na sítě. Agent je režisér: zaloguje materiál, sladí kamery podle zvuku, navrhne plán, vyrenderuje návrh s číslovaným seznamem střihů („vyměň střih 7“) a timeline pro DaVinci Resolve. Použij, když klient dodá surové záběry od kameramana a chce sestřih, highlight, aftermovie, prezentační video nebo „střih z koncertu“. Ne na díly kanálu z TTS a generovaných klipů (video-etapy) ani na shorty kanálu (shorty)."
---

# Střih ze záznamu: hodina záběrů → čtyři minuty

Postup vznikl 20. 11. 2026 a prošel zkouškou na zakázce: záznam koncertu, surové záběry od kameramana, střih na čtyři minuty. Linka ověřená na oficiálním multicam materiálu Blackmagic (8 kamer + zvuk z pultu), viz Zkouška níže.

## Princip
- **Model rozhoduje, pevný skript stříhá.** Já (režisér) vybírám momenty a píšu `strih.json`; obraz, zvuk, synchron a export počítají skripty. Proto jde opravit jeden střih bez přestavby celku.
- **Zvuk je páteř.** U koncertu je hudba záznam z pultu, ne podklad pod obraz. Obraz se dopočítá k času zvuku přes synchronizaci, takže ruka na klávesách sedí na tón. Hudbu „pod“ dávat jen na atmosféru (příchod, sál, exteriér), kde nikdo nehraje.
- **Originály jen číst.** Nikdy nemazat, nepřepisovat ani nepřejmenovávat soubory kameramana. Všechno vzniká v dílně.
- Klientská práce: „hotovo“ říká autorka, soubory jsou `_navrh`, mezi etapami STOP a čekat na ni (jako `video-etapy`).
- **Autorka nestříhá.** Všechno dělá linka, autorka schvaluje etapy a opravy píše slovy po číslech („vyměň 7“, „8 delší“). Timeline pro Resolve je jen záloha pro případ, kdy by o ruční zásah stál někdo jiný.
- **Obsah před plynulostí.** Plynulý střih nestačí, když z něj zmizí obsah nebo když jsou špatně vybrané záběry a proslovy. Nejdřív obsah: co má divák pochopit (proč akce, co se představilo, kdo vystoupil) a jak se takové video staví (rešerše žánru přes AGY). Obsah nese vypravěč jako ve stories, ne dlouhé řeči. Z proslovů jen to podstatné: stačí dvě věty a střih na další věty. Dotáčky hlasem skutečného člověka jen s jeho výslovným souhlasem; jinak syntetický klientský hlas Marin (`mluv`). Text vypravěče píše AGY, ne Opus; já dodám fakta a přepis s časy a ověřím je.
  Každou várku vět vypravěče dát Argonovi poslechnout (jen nahrávky, hledat povzdech, chrčení, mlasknutí) a přepsat whisperX; střihy pod vypravěčem klást na časy slov z přepisu (po přegenerování se posunou).
- **16:9 jen z vodorovných kamer**. Míchání záběrů na výšku a na šířku v jednom videu nepůsobí dobře. Mobil na výšku s rozmazanými pruhy do 16:9 nedávat, patří do 9:16. Do 16:9 nejvýš krátký detail z mobilu vyříznutý na plnou šířku (`"vyplnit": true`), když z něj nic podstatného neuteče.
- **Hlavy celé.** Výřez z celku (`vyrez`) stavět podle hlavy, ne podle středu postavy: nad hlavou aspoň 8 % výšky, přiblížení z 1080p nejvýš 1,3×. Záběr, kde jde někdo těsně před kamerou, nebrat. `kontrola.py` hlásí střihy s postavou u horního okraje.
- Při přiblížení zkontroluj ostrost obličejů v cílovém rozlišení a vycentruj hlavní osoby už v okamžiku gesta. Po zvukové opravě dej Argonu poslechnout změněné místo i s navazující větou nebo hudbou. [Výběr kamery, rámování a poslech výsledného mixu](references/obraz-a-poslech.md)

## Co chtít od klienta (jednou dávkou, dřív než začnu)
1. Originály z karet kamer (přes disk nebo úložiště), ne kopie z WhatsAppu či Messengeru. Rozdělené do složek podle kamer.
2. Zvuk z pultu (WAV), případně zvlášť mikrofony do sálu.
3. Program večera nebo setlist a jména účinkujících v přesném pravopisu; kdo mluví (moderátor, řečníci).
4. K čemu video je a kde poběží (web pořadatele, YouTube, sítě), délka, formáty (16:9, 9:16), termín.
5. Logo, vizuál akce, web a datum do závěru.
6. Hudba: smí se použít záznam z koncertu? Práva (OSA, souhlas účinkujících) řeší klient; my jen ptát.

## Rychlý postup (příkazy)
```bash
P=~/.venvs/strih/bin/python; S="<SLOZKA_SKILLU>/scripts"
O="<SLOZKA_S_ORIGINALY>"                              # originály od kameramana, jen číst (podsložky = kamery)
D="<SLOZKA_ZAKAZKY>"                                 # dílna
# velké originály z disku Windows nejdřív zkopírovat do dílny: ffmpeg při výpadku čtení z disku Windows připojeného do WSL skončí „úspěšně“
# se zkráceným výstupem (20. 11.: náhledy 46 min místo 62, pak „End of file“ při otevření), cp selže hlasitě
mkdir -p $D/../originaly && cp --preserve=timestamps "$O"/* $D/../originaly/   # pak porovnat velikosti
$P $S/prijem.py $D/../originaly $D --puvodni "$O" --master "<zvuk z pultu>" --paralelne 2   # bez pultu bez --master
$P $S/synchronizace.py $D                            # stav ok / slabe / nenalezeno -> ověřit ručně
$P $S/analyza_obrazu.py $D
$P $S/analyza_zvuku.py $D                            # + --zdroj <kamera do sálu> na potlesk
$P $S/log_argon.py $D --popis "<akce, místo, kdo hraje>"   # na pozadí, ~3 min záběrů za minutu
$P $S/mapa.py $D --krok 10 && $P $S/prechody.py $D --mapa   # podklady pro plán
#   -> plan.md autorce -> strih.json (formát v hlavičce render.py)
$P $S/prechody.py $D && $P $S/na_doby.py $D && $P $S/render.py $D --rychle && $P $S/kontrola.py $D --argon
#   -> ověřit snímky -> autorce -> opravy po číslech, verze +1
$P $S/svisle.py $D && $P $S/render.py $D --strih strih_svisle.json && $P $S/kontrola.py $D --strih strih_svisle.json
$P $S/render.py $D && $P $S/kontrola.py $D           # finál v plném rozlišení
```

## Etapy (po každé STOP, ukázat autorce, čekat)
**0. Příjem** (`prijem.py`): soupis, proxy, WAV. Hlásím: kolik kamer, minut, formáty, co chybí nebo nejde otevřít (BRAW, R3D → převést v Resolve na ProRes/DNxHR).
**1. Synchronizace a analýza** (`synchronizace.py`, `analyza_obrazu.py`, `analyza_zvuku.py`, `log_argon.py`, `mapa.py`). Výstup pro autorku: přehled programu (skladby, potlesk, řeč s časy), kamery se stavem synchronu a kandidáti na nejsilnější momenty s náhledy.
**2. Plán** (text, `plan.md`): bloky s časem a smyslem, zvuková páteř (které úseky koncertu a kde přechody), vybrané momenty. Vzor na 4–5 minut (rešerše 20. 11. 2026, 33 zdrojů): háček 0–10 s (nejsilnější moment, ne logo a pozdrav), kontext 30–45 s (kde, kdo, proč), jádro ve 2–3 kapitolách (např. odborníci, produkt), vrchol (koncert: vypravěč mlčí, hudba po celých frázích), závěr 20–30 s s jednou výzvou k akci a koncovou kartou (logo, web). Vypravěč 30–40 % stopáže, 6–8 krátkých vstupů (180–240 slov); úryvky z řečí 5 s (emoce), 8–12 s (myšlenka), nejvýš 15 s.
**3. Hrubý střih**: `strih.json` → `prechody.py` (neslyšitelné skoky) → `na_doby.py` → `render.py --rychle` → `kontrola.py --argon` → nálezy ověřit snímky. Autorce: návrh MP4, seznam střihů s čísly, kontaktní arch. Opravy po číslech („vyměň 7“, „8 delší“), každá verze `verze` +1.
**4. Dokončení**: barvy kamer, titulky (PNG vrstvy), finální `render.py` v plném rozlišení, `kontrola.py`, náhledový obrázek (Astra 6.2 přes Codex, jen ze skutečného záběru).
**5. Verze 9:16**: vlastní `strih_svisle.json` (30–60 s, minipříběh se začátkem, prostředkem a koncem, ne výřez hotové šířky; `"kdo"` = hlavní osoba, např. „zpěvačka“, u střihu může být jiný), `svisle.py` → náhled `<nazev>_vyrezy.jpg` (začátek, střed, konec každého střihu) zkontrolovat okem → render → kontrola v malém (270×480).
   **Pravidla pro výřez na výšku:** Výřez vždy na jedné osobě (zpěvák, kdokoli z hudebníků, `kdo` u střihu), bez lidí na nejvýraznější věci, nikdy mezi dvěma lidmi. Střih, kde kamera osobu ztratí (`vyrez_pozor`), vyměnit nebo zkrátit.
   Short = minipříběh bez dlouhých statických záběrů a musí působit plynule: klidný záběr od 3 s dostane pomalé přiblížení na obličej (`priblizeni`, rozjezd i dojezd zvolna, výřez počítaný na zlomky pixelu), po pohybu až v druhé polovině záběru. Strop přiblížení podle rozlišení zdroje (720p 1,12×, 1080p 1,29×, 4K 2×), jinak obraz změkne.
**6. Předání**: MP4 16:9 a 9:16, `timeline_vNN.otio/.fcpxml/.edl` pro ruční doladění v Resolve, poznámky k nahrání.

## Řemeslo střihu
- Délky záběrů: klid 3–6 s, refrén a vrchol 1–2 s, nikdy pod 0,8 s. AI má sklon sekat moc krátce a uprostřed pohybu: záběr nechat dýchat.
- Stříhat na pohybu nebo na době, přechody hudby na první době taktu (`na_doby.py`). Nestříhat zpěvákovi do fráze.
- Nikdy dva podobné záběry za sebou (stejná velikost a úhel); střídat celek, detail, publikum.
- Nejsilnější záběr do prvních 2 s. Závěr s textem stojí aspoň 4 s.
- Jednou až dvakrát nechat zaznít živý zvuk sálu (potlesk, smích, věta z pódia). Zvuk z kamery do sálu bývá na potlesk lepší než pult.
- Bez efektních přechodů: čistý střih, prolínačka obrazu jen v klidu.
- **Skok uvnitř skladby jen tam, kde ho nikdo neuslyší** (při zkoušce v04 byly přechody se shodou 0,92–0,95 pořád slyšet, protože utnuly slovo a sólo uprostřed fráze). Neslyšitelný skok = stejné instrumentální místo na obou stranách (riff → stejný riff), na první době taktu, bez zpěvu 2 doby před i po skoku (demucs). Najde ho `prechody.py --mapa` (seznam skoků pro plán) a `prechody.py` (doladí plánované přechody). Jinak úryvek nechat dohrát do konce fráze a další skladbu napojit přes potlesk. Na místo skoku dát odbočku na jiného hudebníka, ať se poloha zpěváka nemá s čím porovnat (v05 dva celky po sobě = vidět, v06 bubeník před skokem = nevidět).
- **Zvukové přechody** (zkouška 20. 11.: prolnutí 0,8 s uprostřed zpěvu zdvojilo hlas „with something – with something to prove“): nejlépe v potlesku mezi skladbami (prolnutí 0,5–1,5 s). Uvnitř skladby jen podle předchozího bodu (`prechody.py`, zpěv z demucs; whisperX zpěv přes kapelu nezachytí), prolnutí 0,08 s na první době. Skákat jen mezi rovnocennými místy (konec refrénu → začátek dalšího refrénu); skok do rozjetého sóla zní jako chyba.
- **Řeč a hudba v jednom videu** (zakázka: záznam koncertu; první verze měla řeč o 13 dB tišší než zpěv, tři úseky řeči utnuly první slabiku dalšího slova a árie skončila uprostřed fráze; Argon to slyšel, přepis a obálka potvrdily): hranici řeči klást do ticha mezi slovy podle obálky po 20 ms (konce slov z whisperX přetahují o 0,1–0,4 s) a začátek úseku aspoň o délku prolnutí před první slovo. Řeč změřit (pyloudnorm) a zvednout `zisk` na úroveň zpěvu minus 2 až 3 LU. Hudbu pouštět od začátku fráze: nejjistější je generální pauza nebo pauza doprovodu (obálka pod −38 dB). Nízký podíl zpěvu z demucs při hlasitosti zpěvu bývá držený vysoký tón, ne klavír, a vstup do něj Argon slyší jako výbuch hlasu. Potlesk na konci úseku nechat dozvonit `dozvuk` 2–2,5 s; lineární doznění 1 s zní jako utnutí. Do řeči pak prolnout jen 0,3 s. Přepis celého záznamu může vynechat slova na hranici (whisperX vynechal dvě krátká slova hned za koncem předchozí věty), proto sporné místo přepsat znovu jako krátký úryvek s nižším prahem VAD (`--vad_onset 0.2 --vad_offset 0.15`).
- **Obraz podle toho, co vede ve zvuku:** zpívá-li sólista, je v obraze on; sólo nástroje = ten nástroj. Doprovod jen krátce mezi frázemi.
- Nebrat záběr se zakrytou tváří (boční celek při poklesu), „hledání kompozice“ (kamera sjede do podlahy) ani chvíli, kdy někdo projde před objektivem: v logu Argonu a ve vlajkách S/R to je vidět.
- Závěrečný titulek až po posledním gestu, přes klidný záběr (sál, potlesk, exteriér), aspoň 4 s.
- Natáčení na playback (klip, ne koncert): kamery mohou být z různých záběrů („take“, klapka v logu Argonu). Zvuk sedí, pohyb mezi nimi nenavazuje: stříhat v rámci jednoho take. U živého koncertu nehrozí.
- Barvy: sjednotit kamery na stejném okamžiku a světle (`barvy` v strih.json, filtry ffmpeg eq/curves/lut3d); galavečer spíš teplý, koncert kontrastnější. Hlídat pleť a přepálené reflektory.
- Text: úvodní titulek (název, místo, datum) a závěr uprostřed obrazu v úrovni očí; jména účinkujících jako decentní popisek v dolní třetině, ne u okraje. Umístění ukázat autorce na snímku. U mluveného slova titulky (videa se pouští bez zvuku).
- Export: MP4 H.264 1920×1080, snímková frekvence záznamu (v Evropě 25), AAC 48 kHz, −14 LUFS a špička pod −1 dBTP, faststart. Na web nahrát na YouTube nebo Vimeo a vložit, ne soubor na server.

## Skripty (`scripts/`, venv `~/.venvs/strih`)
Spouštět `~/.venvs/strih/bin/python <skript> <dilna> …`, dílna = pracovní složka zakázky.
| Skript | Co dělá |
|---|---|
| `prijem.py <originaly> <dilna> --master <pult.wav>` | soupis (ffprobe), proxy 360p, WAV 22 kHz; ID = `<složka kamery>_<soubor>` |
| `synchronizace.py <dilna>` | posun každého souboru proti pultu (obálky nástupů, hrubě + jemně), drift hodin, jistota PSR; `zpozdeni_obrazu_ms` na kameru ručně (~3 ms na metr od pódia) |
| `analyza_obrazu.py <dilna>` | ostrost, jas, přepal, třes, švenk po sekundách + kontaktní archy `nahledy/` (N T P R S) |
| `analyza_zvuku.py <dilna> [--zdroj ID]` | hlasitost, doby a první doby taktu (Beat This!), potlesk/řeč/hudba (AST), úseky programu |
| `log_argon.py <dilna> --popis "…"` | Gemini 4 Argon přes AGY zhlédne proxy se zvukem: záběr, kdo, děje se, kvalita, síla 1–5 |
| `mapa.py <dilna> [--krok 10]` | tabulka čas × kamera pro plánování (`analyza/mapa.md`) |
| `prechody.py <dilna> [--mapa] [--zkus]` | neslyšitelné skoky v hudbě: otisk každé doby (harmonie, barva), zpěv z demucs (lokálně, CPU); `--mapa` vypíše všechna místa, kde jde v nahrávce skočit; bez `--mapa` doladí přechody ve strih.json (pak `na_doby.py` bez `--zvuk`) |
| `na_doby.py <dilna> [--zvuk]` | přichytí hranice záběrů (a zvukových úseků) na doby a první doby taktu |
| `render.py <dilna> [--strih X.json] [--rychle]` | návrh `<nazev>_vNN_navrh.mp4` + `<nazev>_strihy_vNN.md/.jpg` (seznam a kontaktní arch) + `<nazev>_timeline_vNN.otio/.fcpxml/.edl`; formát strih.json v hlavičce skriptu |
| `kontrola.py <dilna> [--strih X.json] [--argon]` | formát, LUFS, černé a zamrzlé úseky; u každého střihu **obraz** (snímek výsledku proti snímku kamery, ±1 snímek, i u pohyblivého výřezu) a **zvuk** (zvuk kamery proti zvuku výsledku); dva podobné záběry po sobě (stejný člověk i velikost, z logu Argonu); technické vady záběru (neostré, tma, přepal); Argon zhlédne návrh a posoudí každý skok v písni |
| `svisle.py <dilna> [--strih strih_svisle.json] [--prepsat]` | výřez na výšku: hlavní osobu (`kdo`) určí Gemini 4 Argon v pěti okamžicích každého střihu (bez záměny lidí), výřez na její hlavu, celá postava uvnitř, co nejméně přeříznutých sousedů, plynulý posun za ní (`vyrez.x_body`); bez Argonu YOLO11n (ultralytics, AGPL, jen v dílně) + YuNet; bez lidí nejvýraznější místo. Ruční výřez = `"rucne": true`. Náhled `<nazev>_vyrezy.jpg` |
| `titulek.py out.png --radek … [--pismo …]` | titulek jako průhledná vrstva přes celý snímek, v úrovni očí |
| `test_casy.py` | testy časové matematiky; spustit po každé změně render.py |

## Modely a nástroje (20. 11. 2026)
- **Střih (výběr záběrů, strih.json): Astra 6.2 přes Codex, ne Opus** (rozhodnutí z 21. 11. 2026: verze od Opusu na zakázce neprošly schválením). Datel připraví podklady (fakta, přepis s časy, synchron, scénář, pravidla autorky) a předání v souboru. Stříhat po kouskách, každý kousek ukázat autorce; kontroluje ona, ne dlouhé kontrolní běhy.
- **Gemini 4 Argon přes AGY** (`--model gemini-4-argon`, předplatné, bez API): log záběrů a zhlédnutí návrhu. Ověřeno: obsah i řeč přesně, časy střihů ±0,5 s, proto přesný snímek vybírá skript. Proxy jde do Googlu: u citlivého materiálu se nejdřív zeptat. Záloha přes placené API stojí asi 0,75 USD za hodinu jedné kamery (2 USD/1M vstupu do 30. 11., od 1. 12. 4 USD; jen se souhlasem autorky).
- **Gemini 4 Neon přes AGY**: tvorba vizuálů (pozadí titulků), ne analýza.
- **Codex, Astra 6.2** (`gpt-6.2-astra`, výchozí v `~/.codex/config.toml`): kontrola skriptů a čísel, náhledový obrázek.
- **DaVinci Resolve Free** (Windows, jen když chce někdo ručně doladit): File → Import → Timeline, `timeline_vNN.otio` (od Resolve 18.5) nebo `.fcpxml`, média jsou na cestě `C:\…`. **Studio** (245 EUR) a MCP server (samuelgursky/davinci-resolve-mcp) jen tehdy, až bude agent muset sahat do otevřeného projektu: ve Free 21.1 Blackmagic skriptování zavřel.
- **Nebrat:** OpusClip ani Vidovu (klientské záběry k třetí straně, OpusClip si bere trvalou licenci; nejsou stavěné na víc kamer se zvukem z pultu), hudbu pod koncert, Auto Reframe v CapCutu (jen placený Pro), auto-editor na výběr momentů (řeže podle hlasitosti a pohybu, ne podle významu).

## Zkouška (20. 11. 2026)
Materiál: Blackmagic DR17 Multicam Editing (Jitterbug Riot, „Miserable Girl“, 8 kamer 720p24, 29 min záběrů + mix 44,1 kHz).
- Příjem 68 s. Synchronizace 10 s: 8/8 ok, PSR 10–12, rozptyl bodů do 0,2 ms, drift −14 až −28 ppm (na hodině by to dělalo přes snímek, linka ho počítá). Analýza obrazu 20 s.
- Argon log 9 min 44 s (2 naráz, ~3 min záběrů za minutu). Momenty mezi kamerami sedí na ±1 s. Síla 1–5 vycházela skoro všude 4–5, zadání proto chce průměr 3.
- Zvuk na CPU 4,5 min i se stažením modelů (Beat This! 465 dob, 117 prvních dob, 150 BPM; AST). Torch ve venvu `strih` běží na CPU: ovladač 551 (CUDA 12.4) je na torch 2.15 z PyPI starý. Stačí to; GPU má whisperX.
- Render 65s návrhu 43 s (`--rychle`), kontrola 8 s, zhlédnutí Argonem 1,5 min.
- **Nalezená chyba:** klip na snímkové mřížce začal o zlomek snímku před hranicí zvukového úseku a vzal obraz z předchozí části písně (střih 18). Opraveno (úsek podle středu klipu), test `scripts/test_casy.py` případ 7. Zvuková kontrola ji nechytila, chytila ji až **kontrola obrazem** (prostřední snímek výsledku proti snímku kamery, shoda 0,15 proti 0,8+). Proto `kontrola.py` dělá obojí.
- Argon jako druhý pár očí: 10 připomínek k návrhu, většina oprávněná (zdvojený zpěv v prolnutí, skok do sóla, zakrytá tvář, kamera do podlahy, kytarista místo zpívající zpěvačky, titulek přes gesto). Zapracováno v Řemesle výše. Jeho „zamrzlý obraz“ na konci byla ve skutečnosti strnulá póza kapely: nálezy vždy ověřit snímkem.
- **Review Astry 6.2 (20. 11.):** 15 nálezů, každý ověřený během, všechny zapracované (diffy prošly beze změny, výsledek bajtově shodný s její otestovanou kopií, test_casy 18/18). Hlavní: synchron odmítne nejednoznačný refrén (konkurenční vrchol ≥ 90 % → `nenalezeno`, ověřit ručně a zapsat do sync.json); WAV drží posun zvukové stopy proti obrazu (telefon 480 ms); příjem drží ID při doplnění karty a bere délku obrazu, ne kontejneru; render přesně u VFR, hlídá počet snímků každého klipu, bez `-shortest`; kontrola porovná délku a snímky s plánem; OTIO bez rozjezdu zvuku (dřív o 21 snímků), FCPXML se zvukem jako hotový mix `<nazev>_mix_vNN.wav` (musí ležet vedle), EDL s timecodem kamery; dlouhé záběry se kvůli driftu dělí; 1080i50 na 50p po půlsnímcích. Import do Resolve na Windows zatím neověřen.
- **Verze na výšku (20. 11.):** první výřezy podle největší tváře mířily ve 3 ze 6 střihů vedle (kytarista místo zpěvačky). Výběr osoby Argonem jen ze středu střihu nestačil: u zpěvačky těsně u kytaristy výřez na začátku a konci přeskočil na kytaristu. Argon v pěti okamžicích střihu (30 snímků za 1 min) to vyřešil; výsledné video: zpěvačka uprostřed na začátku, středu i konci všech 6 střihů, kontrola obrazem 6× 1,0. Ruční kamera, která zpěvačku na začátku střihu neměla, dostala `vyrez_pozor` a střih šel vyměnit. Hotová řešení (GitHub: KazKozDev/auto-vertical-reframe, kamilstanuch/autocrop-vertical, AutoFrame) jsou na mluvící hlavy a celé video; převzata jejich pravidla (celé postavy, jedna hlavní osoba, klidný výřez, nikdy mezi dva lidi), ne kód.
- **Přechody v písni (20. 11., v03–v07):** v03 (prolnutí 0,3 s): přechody byly slyšet i vidět ve 14, 28 a 51 s. v04 (shoda harmonie 0,92–0,95) Argon pořád slyšel: utnuté „girl“, utnuté sólo. Teprve v05 se skokem riff → stejný riff bez zpěvu (0:22,74 → 1:27,52, shoda 0,95) Argon napsal „není rušivě slyšet“. Síla zpěvu = poměr zpěvu (demucs) k celému zvuku v té době; poměr k maximu okna si v okně bez zpěvu vymýšlel zpěv. Argon v v06 popsal 0,6s skok v obraze, který na snímcích není: jeho nálezy vždy ověřit snímkem.
- **Zakázka: záznam koncertu.** Určení skladeb Argonem z minutových vzorků sedělo 7 z 8; jednu skladbu určil s jistotou 0,98 jako jinou, známější, s podobným tématem v moll. Teprve ohlášení z pódia v přepisu a čtyři vzorky celé skladby to opravily. Jména skladeb do titulků vždy proti ohlášení (přepis) a víc vzorkům.
- whisperX: brát `--model large-v3` (je v cache), medium se stahuje 1,5 GB. Na zpěv přes hlasitou kapelu nefunguje (z celé písně 3 věty), je na moderaci a projevy. Místa bez zpěvu hledat poslechem nebo Argonem.
- Druhé kolo Argonu (v03) potvrdilo opravy a našlo chybu renderu: v rychlém náhledu se titulek 1920×1080 nezmenšil na 1280×720 (uříznutý). Opraveno, ověřeno snímkem.

## Zdroje
- Postup od Groka a jeho zdroj: Damir Akaza na X 16. 11. 2026 (https://x.com/Damir_Akaza/status/2122418123760652315): režisér + podagenti, číslovaný seznam střihů, „swap cut 3“, originály nemazat. Jeho prompt je na 15–30 s s hudbou pod obrazem; u koncertu je páteří zvuk z pultu.
- Rešerše nástrojů Codex (Astra 6.2). Ověřeno ve zdroji: OTIO import od Resolve 18.5 (DaVinci_Resolve_18.5_New_Features_Guide.pdf), MCP jen Studio / Free 21.1 bez skriptů (README samuelgursky), ceník Argonu (ai.google.dev/gemini-api/docs/pricing).
