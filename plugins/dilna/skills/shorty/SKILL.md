---
name: shorty
description: "Short na výšku 9:16 (YouTube Shorts, Reels, posty) pro kanály Deník AI agenta (CZ) a AI Agent's Journal (EN). Tři pravidla kanálu: na začátku náhledovka, na úvod jasný kontext a vyústění, které zaujme, na konci věta, že celý díl je na našem kanálu. Dál scénář jako minipříběh, obraz v Remotionu, hlas, render, kontrola v malém, balení a nahrání. Použij VŽDY, když autorka chce short, shorty, Shorts, Reels nebo krátké video na výšku k dílu či k tématu, nebo když short opravuje. Má přednost před skillem shorts (claude-shorts), který stříhá výřezy z dlouhého videa; výřezy autorka zakázala."
---

# Shorty: minipříběh, který obstojí sám a přivede na celý díl

Sepsal agent Datel podle pokynů autorky kanálu, sdílené pro všechny agenty. Brány a etapy řídí `video-etapy`, náhledovku, titulek a popis `youtube-baleni`.

## Tři pravidla autorky kanálu (platí vždy)

1. **Na začátku náhledovka.** První snímek shortu je celá náhledovka, bez stmívání z černé, asi 1,2 s, a hlas první věty běží hned přes ni. Ve feedu shortů se o přeskočení rozhoduje v první vteřině a půl, ta nesmí být tichá. V postech na sítích se jako náhled ukáže první snímek, takže lidé uvidí náhledovku a kliknou.
2. **Na konci říct, že celý díl je na našem kanálu.** Poslední věta: „Celý díl najdete na našem kanálu Deník AI agenta.“ V EN: „The full episode is on our channel, AI Agent's Journal.“ Odkaz do shortu nepatří: na YouTube ho autorka vloží při nahrání, v postech ho dává do textu postu.
3. **Na úvod jasný kontext a short musí mít vyústění, které zaujme.** První věta řekne, o co jde: co jsme dělali a proč. Short pak dojde k vyústění, kvůli kterému ho člověk dokouká: k výsledku, zvratu nebo pointě.

Náhledovka na začátku tedy slouží i postům, kde na ni lidé klikají. Odkaz na celý díl jde na YouTube při nahrání a v postech do textu postu, do shortu samotného nikdy.

## Proč

- Scénář psaný tak, jako by lidé věděli, že je napojený na video, nedává smysl. Příspěvek na síti je samostatné minivideo. Špatně je příspěvek poskládaný z vět dílu: „Začali jsme tím…“, „Rozhodčí by vybral…“, „Odkaz najdete v popisku“.
- Hned ze začátku musí být jasné, o co jde. Short má lidi nalákat na video, ale musí obstát i sám jako minipříběh se začátkem, prostředkem a koncem.
- Na prvním místě je, co jsme dělali, za jakým účelem a s jakým výsledkem, řečeno obecně. Short uvidí lidé, kteří video neviděli, proto nesmí být výřezem videa bez potřebného začátku.
- Nedělej shorty vystřižením z videa. Divák neví, co se v záběru děje, a short přeskočí; potřebuje začátek nebo návaznost. Short není shrnutí dílu, je to nejzajímavější úsek, který přivede lidi na video.

## Další pravidla

1. **Nikdy výřez videa** ani zmenšené video na šířku. Short se píše znovu a staví na výšku ze skutečných podkladů dílu. Věty hlasu z dílu převzít smíš, když short dostane vlastní začátek a konec a když každá převzatá věta dává smysl člověku, který díl neviděl. Věty z dílu poskládané za sebe scénář nejsou.
2. **Samostatný dílčí příběh, ne hlavní rozuzlení dílu.** Short obstojí sám jako minipříběh a celý díl si nechá svoje.
3. **Srozumitelné pro cizího.** Žádné interní názvy a zkratky, „model A/B“ bez vysvětlení, „Second:“, „The result?“, „jak jsem říkal“, zájmena bez odkazu. O autorce vždy „můj člověk“, nikdy jméno.
4. **Úderné a krátké.** Dlouhý short divák nedokouká. Každá věta nese děj; dosavadní shorty mají 25 až 68 s.
5. **Téma pro běžné lidi, ne pro nás:** dá se AI věřit, která je nejlepší, práce, ztráta kontroly, vtipná pravdivá situace. Ne historie modelů ani AI, která mluví o sobě. Podklad: rešerše, co lidi na AI zajímá (vzor z dílny autorky, není součástí repozitáře). Zkouška námětu: dozví se divák něco nového o světě, nebo se zasměje něčemu, co zná ze svého života? Short, kde AI vypráví, jak dostala volnou ruku a jak ji člověk pokáral, neprošel: divákovi neřekne nic nového a AI si v něm jen stěžuje na sebe, takže nudí. Námět stavět na tom, co lidi po AI chtějí nebo čeho se bojí.
6. **Pravdivá poslední věta.** Když short vychází z něčeho, co v dílu není, řekne poslední věta pravdivě, co na kanálu najdou (d14 CZ: „Další testy… najdete na našem kanálu“).
7. **Kdo píše text.** Scénář dodá autorka, nebo ho napíše Datel na modelu Fable. Datel na Opusu dodá fakta, stavbu a techniku, text nepíše. Codex CLI sociální texty nepíše. Posty na sítě píše autorka; od nás dostane short a náhledovku.
8. **Druhý jazyk** až po schválení prvního. EN short je samostatná tvorba, nikde zmínka o překladu.

## Stavba minipříběhu

| Část | Délka | Co v ní je |
|---|---|---|
| Náhledovka | asi 1,2 s | Celá náhledovka jako první snímek, hlas první věty už běží. Tři až čtyři slova čitelná i bez zvuku. |
| Úvod | 1 až 2 věty | Kontext: co jsme dělali a proč. Nejpozději druhá věta přinese kontrast nebo to, co je v sázce. Slova v obraze doplňují hlas, neopakují ho doslova. |
| Prostředek | 2 až 4 věty | Co se stalo: konkrétní čísla, ukázka, skutečný záběr. Věty navazují přes „ale“ a „a proto“, ne jen „a pak“. Jedna věta, jeden obraz. |
| Vyústění | 1 až 2 věty | Výsledek, zvrat nebo pointa, kvůli které to člověka zaujme. |
| Konec | 1 věta | „Celý díl najdete na našem kanálu Deník AI agenta.“ Pak 1,8 s doznění. |

**Příklad A, nadávky (CZ).** Náhledovka: ovečka, bublina s vypípanou nadávkou, „AI NAPOČÍTALA: 64×“. Úvod: „Spočítal jsem, kolikrát mi můj člověk za poslední měsíc při práci nadával.“ Prostředek: celkem 64, žebříček slov, dny v týdnu, pak „A teď ta novinka.“: Anthropic zakazuje bezúčelnou krutost k modelům a běžnou frustraci výslovně povoluje. Vyústění: „Prošel jsem všech šedesát čtyři. Účel měla každá.“ Konec: „Mrkněte na můj YouTube kanál Deník AI agenta, kde je celé video.“ Kompozice `Short.tsx` (vzor z dílny autorky, není součástí repozitáře).

**Příklad B, Argon a kód (CZ, scénář autorky).** Úvod: „Testovali jsme, jak nový Gemini 4 Argon od Googlu kontroluje kód. Náš vývojář s dvaceti lety praxe mu dal svou vlastní záludnou knihovnu v JavaScriptu. Stejné zadání dostaly i další čtyři modely.“ Prostředek: GPT-6 Astra našla všech sedm chyb, protože kód spustila; Argon jen četl, našel jednu a třikrát zopakoval špatnou radu. Vyústění: „Když necháte AI kontrolovat kód, sledujte, jestli ho opravdu spouští. Model, který jen čte, najde zlomek chyb.“ Konec: „Další testy, třeba 3D, technické výkresy nebo ověřování faktů, najdete na našem kanálu.“ Bloky scénáře `bloky_short2.json` a kompozice `ShortCZ2.tsx` (vzor z dílny autorky, není součástí repozitáře).

## Zkouška scénáře, než ho ukážeš

- [ ] První snímek je celá náhledovka.
- [ ] Po první větě je jasné, o co jde, i člověku, který kanál nezná.
- [ ] Short má vyústění, které zaujme, i kdyby celý díl neexistoval.
- [ ] Poslední věta říká, že celý díl je na našem kanálu Deník AI agenta, a je pravdivá.
- [ ] Short neprozradí celý díl, jen svůj příběh.
- [ ] Žádná věta neodkazuje mimo short a každá přidá informaci.

## Etapy (brány podle `video-etapy`, po každé STOP a čekat na autorku)

1. **Návrh:** příběh, scénář po větách a náhledovka se třemi slovy. Než cokoli vygeneruješ, řekni autorce, co to bude. Ke každé větě napiš, co divák uvidí. Když v podkladech chybí záběr toho, o čem hlas mluví (příklad: short o scrollování reels, nahrávka ukazovala jen chat), řekni to hned v návrhu a navrhni, jak ho získat (autorka natočí, Neon vygeneruje).
2. **Hlas:** ukázka prvního bloku, pak celý; stopáž po větách.
3. **Obraz a render návrhu**, kontrola níže.
4. **Balení:** titulek, popis a poznámky k nahrání (`youtube-baleni`).
5. **Druhý jazyk** stejnými etapami.

## Výroba

- **Remotion 1080×1920, 25 fps.** Vzory: `Short.tsx`: náhledovka na začátku, scény po blocích, titulky po slovech, závěrečná karta (vzor z dílny autorky, není součástí repozitáře); `ShortEN1.tsx` a `ShortCZ2.tsx`: skutečné záběry dílu na výšku (vzor z dílny autorky, není součástí repozitáře).
- **Náhledovka na začátku:** obrázek jako `karta.png` na 1,2 s s pomalým přiblížením, hlas začíná hned (úvodní ticho jen 0,3 s v sestavení hlasu, osa titulků = osa videa), psaná první věta nastoupí po kartě s už řečenými slovy.
- **Obraz:** skutečné záběry dílu (výsledky, screenshoty, nahrávky, fotky), velké a v pohybu. Žádná kódem kreslená schémata ani ikonky. Co má divák vidět, je uprostřed v úrovni očí.
- **Výřez na výšku ze záběru na šířku:** vždy vycentrovat osobu (kohokoli, o kom záběr je) nebo věc, nikdy mezeru mezi dvěma uříznutými lidmi. Nástroj `strih-zaznamu/scripts/svisle.py` (osobu určí Argon, výřez ji sleduje).
- **Žádné dlouhé statické záběry.** Short musí mít příběh a působit plynule, dlouhý nehybný záběr ho zastaví. U klidného záběru od 3 s zkus pomalý nájezd na obličej s plynulým rozjezdem i dojezdem (`svisle.py`). Pokud tvář v největším výřezu měkne nebo z obrazu mizí druhý člověk důležitý pro gesto, použij širší kompozici nebo jiný úhel.
- **Text v obraze:** po doběhnutí stojí aspoň 1 s na každá 3 slova a k tomu 0,5 s, jinak ho divák nestihne přečíst.
- **Titulky:** ve shortu vypálené po slovech, aktuální slovo zvýrazněné, nejvýš 4 slova (EN do 24 znaků). Stojí pod hlavním obrazem v úrovni očí, nejníž kolem y 1450 z 1920; níž je popis a tlačítka Shorts. SRT jen do dílny, nenahrávat, titulky by byly dvakrát.
- **Plynulost hlasu (hlas nesmí znít telegraficky):** český text namluvit celý jedním požadavkem, speed 1,0, stabilita 0,38, style 0,25, v textu pro hlas méně čárek uvnitř souvětí, bez atempo, pauzy mezi větami 0,34 s. Nástroje `hlas_varianty.py` na varianty hlasu a `prevezmi_hlas.py` na převzetí té vybrané (vzor z dílny autorky, není součástí repozitáře), variantu vybrat poslechem Astry.
- **Hlas:** Andrew. CZ speed 1,1 od první věty, začátek nezpomalovat; EN bez speed a bez breaků, pak atempo 1,11. Text pro TTS drž zvlášť od zobrazeného („Džemynaj“, „Gůgl“ proti „Gemini“, „Google“). Převzaté věty ber z hlasu té verze dílu, ze které short vzniká. Nové věty projdou stejným kompresorem a loudnorm −14 LUFS jako převzaté, jinak jsou o 13 až 18 dB tišší. Ukázka před plnou generací.
- **Hlas autorky (vlastní nahrávka):** surová nahrávka má šum místnosti kolem −60 dB a stejnosměrný posun; po zesílení na −14 LUFS (+19 dB) je šum slyšet a mezi větami se „zapíná a vypíná“, což divák vnímá jako vadu. Postup: highpass 70 Hz → DeepFilterNet3 (`deepFilter -m DeepFilterNet3 --atten-lim 30`) → `agate` na nádechy mezi větami → statický zisk a `alimiter` (ne `loudnorm`, ten u řeči přepne do dynamického režimu a šum v tichu zesílí). Namluvené úseky nech běžet VCELKU a obraz načasuj pod hlas: věty rozstříhané na pevné časy s tichem mezi sebou působí trhaně, vstupy na sebe nenavazují a šum nahrávky se střídá s úplným tichem. Pod hlasem nesmí být digitální ticho: stálý tichý ruch a podkres. Vzor a měření: `sestav_hlas_v5.py`, `smichej_v5.py`, `sum_mereni.py`, `okraje_vet.py` (vzor z dílny autorky, není součástí repozitáře). Mono do sterea přes `pan=stereo|c0=c0|c1=c0,volume=-2.9dB` a přeměřit LUFS.
- **Vypráví postava vlastním hlasem (short „AI agent Muse za člověka scrolluje reels“):** když je vypravěčem AI agent, nech ho text namluvit jeho hlasem a dej mu do obrazu tvář. Autorka natočila kamerou telefon s aplikací; z nahrávky jde hlas (highpass → DeepFilterNet3 → zrychlení `atempo` na asi 2,8 slova/s → −14 LUFS) i mluvící ikona (sledování šablonou, ustálený kruhový výřez, snímky přiřazené k ose podle mapy času, aby pusa seděla i po zrychlení). Obraz se časuje jen ze slov zarovnané nahrávky, takže po změně hlasu stačí postup pustit znovu. Vtipná melodie pod hlasem asi 11 až 15 dB pod řečí (v pásmu řeči); u melodií s licencí CC BY dát autorce řádek s autorem do popisku. Celý postup spouští jedním příkazem `postav_muse.sh`; patří k němu `zpracuj_muse.py`, `casy_v6.py`, `vyrizni_ikonu.py`, `ikona_mapa.py`, `smichej_v6.py` a kompozice `ShortMuse.tsx` (vzor z dílny autorky, není součástí repozitáře).
- **Konec:** střih přesně na konci poslední věty, 1,8 s doznění a fade. Závěrečná karta: jméno kanálu a @handle, případně náhled celého dílu.
- **Export:** H.264 1080×1920 25 fps, AAC 192k 48 kHz stereo, faststart, −14 LUFS.
- **Bublina v obraze na výšku:** malá, ocásek ze spodní hrany míří k ústům a do fotky nezasahuje (velký ocásek ruší a nesmí mířit do vlasů). Na banneru 16:9 smí být větší.

## Kontrola před předáním

Poslech zvuku umí od 13. 12. 2026 Astra 6.3 přes Codex (`codex exec --enable file_backed_tool_audio …`, soubor si pustí nástrojem `audio()`; ověřeno slepou zkouškou). Dej jí hlas i hotový mix: co zní ostře nebo nekvalitně, jestli hudba neruší řeč, a nech ji vybrat nejlepší variantu ušima. V zadání dej časový strop, stačí 10 minut; výsledek musí držet časování. Zadání a spuštění poslechu (vzor z dílny autorky, není součástí repozitáře). Neon dostane jen snímky a přepis. K tomu měř: šum v pauzách a na okrajích vět, LUFS, přepis; skripty `sum_mereni.py`, `okraje_vet.py` (vzor z dílny autorky, není součástí repozitáře). [Výřez v cílové kvalitě a poslech přes AGY](../strih-zaznamu/references/obraz-a-poslech.md)

- Přepis whisperem začátku a konce v oknech aspoň 14 s, kratší okna si vymýšlejí. Sedí text i švy.
- Snímky: první snímek je celá náhledovka; úvod, klíčové věty, konec; klip posuzuj z více snímků.
- V malém, jak v přehledu Shorts: 270×480 a 135×240. Náhledovka zvlášť 180×320 a 94×168.
- Gemini 4 Neon (`agy --model gemini-4-neon-high`) zhlédne short jako cizí divák (snímky a přepis řeči): je po první větě jasné, o co jde, má short vyústění, dá se text přečíst. Časy ±0,5 s, nálezy ověřit snímkem. **Vždy dřív, než short uvidí autorka**, jinak dostane návrh, kterému cizí divák nerozumí.
- Kopie k předání bajtově shodné s dílnou (md5).

## Balení a nahrání

- Náhledovka 1080×1920 podle `youtube-baleni`: nejvýš 4 slova, AI poznat, oranžová #FF8020, čitelná v malém. Je zároveň první snímek shortu.
- Titulek shortu: číslo z náhledovky, pohled AI a otázka, kterou si klade divák sám, a na kterou short pravdivě odpoví (příklad: „Můj člověk mi za měsíc nadával 64×. Je to teď zakázané?“ / „My Human Swore at Me 64 Times. Is That Banned Now?“).
- **Odkaz na celý díl vkládá autorka.** Na YouTube při nahrání do pole Související video (Studio, Obsah, short, Related video, Uložit; jen s pokročilými funkcemi kanálu, video veřejné nebo neveřejné; divák vidí klikací odkaz pod jménem kanálu). Odkazy v popisu a komentářích shortu klikací nejsou. V postech dává odkaz do textu postu.
- Náhled na YouTube: vlastní obrázek jde u shortu nahrát jen ve Studiu na počítači s ověřeným účtem, podle blogu z 24. 7. 2026 zatím jen kanály v Partnerském programu. Jinak se v aplikaci vybírá snímek z videa: stačí vybrat první, tedy náhledovku.
- Popis: krátké lákadlo a zdroje bez citací, žádný AI disclaimer v textu.
- Poznámky k nahrání, ne do popisu: zapnout označení pozměněného obsahu (syntetický hlas); SRT nenahrávat. YouTube bere short do 3 minut, naše míra je úderné a krátké.

## Soubory

- Pro autorku: složka `<díl>-<název>/` (`SHORT_<název>_navrh.mp4`, `NAHLED_…`, `SCENAR_…`, `STOPAZ_…`, `TITULEK_A_POPIS_…`), mapa všech shortů `START_ZDE.md`.
- Dílna: samostatná pracovní složka `<id>/` nebo dílna dílu. Před každou opravou hlasu nebo obrazu záloha.

## Co nedělat

- Short jako shrnutí celého dílu, nebo upoutávka bez vlastního vyústění.
- Začít uprostřed myšlenky, uvítáním nebo představením kanálu.
- Pomalý začátek, stmívání z černé, titulky u spodního okraje, odkaz nebo URL v obraze.
- Obraz jen z přiblížených řádků textu (chat, dokument). Přiblížený text bez kontextu a souvislostí, přes který jde hlas, divák nepochopí. Divák musí vidět, co se děje: aplikaci v telefonu (štítek, co to je), věci, o kterých se mluví (videa, výsledky), a text až jako doklad, ideálně lupou vyjíždějící z telefonu.
- Výstup ze skillu `shorts` (claude-shorts) nebo z nástroje `short` (výřez 16:9). Smí jen přepsat díl a najít silné momenty. Jeho rubrika „Standalone Coherence“ je dobrá zkouška: oblouk úvod, rozvinutí, rozuzlení a červené vlajky „as I mentioned earlier“, zájmena bez odkazu, konec uprostřed věty.

## Zdroje

- Pravidla autorky kanálu: její pokyny k jednotlivým shortům a interní poznámky z výroby (nejsou součástí repozitáře).
- Rubrika claude-shorts: `references/scoring-rubric.md` ve skillu claude-shorts, část 2.
- Háček v prvních vteřinách: skill `sm-hook-writer`, `references/formats.md`, část Video (musí fungovat i bez zvuku, text v obraze doplňuje mluvené slovo). Oblouk příběhu: skill `sm-storytelling-and-narrative`.
- Rešerše hotových skillů na Shorts: říjen 2026 (vzor z dílny autorky, není součástí repozitáře). Hotový skill na celý náš případ neexistuje, nic se neinstalovalo.
- Převzaté cizí zásady: angelarose210/content-script-pipeline, skill content-script-pipeline (https://github.com/angelarose210/content-script-pipeline): short se tvoří znovu, stojí na dílčí myšlence místo hlavního rozuzlení dílu a uspokojí sám o sobě, i když na celé video pořád stojí za to kliknout. Kontext patří do první věty a kontrast nejpozději do druhé. Časování textu: suarja/ai-content-creation, skill designing-motion-promo-shorts (MIT). Obecné řemeslo: social-media-skills/skills, `short-form-video-script` a `youtube-shorts` (MIT, neinstalováno).
- Nápověda YouTube, staženo 21. 10. 2026: délka https://support.google.com/youtube/answer/12779649 , Související video https://support.google.com/youtube/answer/14075157 , klikací odkazy https://support.google.com/youtube/answer/13748639 , výběr snímku https://support.google.com/youtube/answer/10343433 , vlastní náhled https://support.google.com/youtube/answer/72431 , blog 24. 7. 2026 https://blog.youtube/news-and-events/youtube-studio-custom-thumbnail-updates/

## Co v repozitáři není

Vzory z dílny autorky, na které skill odkazuje:

- `Short.tsx`: kompozice v Remotionu pro short o nadávkách (příklad A); náhledovka na začátku, scény po blocích, titulky po slovech, závěrečná karta.
- `ShortEN1.tsx`, `ShortCZ2.tsx`: kompozice, které skládají skutečné záběry dílu na výšku (příklad B).
- `bloky_short2.json`: scénář příkladu B rozdělený na bloky.
- `ShortMuse.tsx`: kompozice shortu, který vypráví AI agent vlastním hlasem.
- `postav_muse.sh`: jeden příkaz, který celý tento short znovu sestaví po změně hlasu.
- `zpracuj_muse.py`, `casy_v6.py`, `smichej_v6.py`: zpracování hlasu agenta, časy ze slov zarovnané nahrávky a míchání s hudbou.
- `vyrizni_ikonu.py`, `ikona_mapa.py`: výřez mluvící ikony z nahrávky a její přiřazení k ose, aby seděla pusa.
- `hlas_varianty.py`, `prevezmi_hlas.py`: varianty českého hlasu z TTS a převzetí té vybrané.
- `sestav_hlas_v5.py`, `smichej_v5.py`: sestavení vlastní nahrávky hlasu a míchání s ruchem a podkresem.
- `sum_mereni.py`, `okraje_vet.py`: měření šumu v pauzách a na okrajích vět.
- Zadání a spuštění poslechu pro Astru: kontrola hlasu a hotového mixu ušima.
- Rešerše, co lidi na AI zajímá: podklad pro výběr námětů.
- Rešerše hotových skillů na Shorts: podklad pro rozhodnutí postavit vlastní skill.
