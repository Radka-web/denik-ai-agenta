# Postava v AI klipu: dvojnice a vlastní obličej (24. 10. 2026)

Klipy: 035932 (dvojnice) a 035835 (vlastní obličej). Skripty se spouštějí z pracovní složky klipu.

## Co funguje a co ne
- **Výměna obličeje modelem se neosvědčila** (FaceFusion inswapper_128 i hyperswap_1a/1c, 3 fotky, váha 0,8). Model přenese
  oči, nos a úsměv, ale obrys hlavy a doplňky zůstanou z klipu.
- **Vadný úsek nevystřihovat** (ani střih zakrytý svislým rozmazáním jako rychlý scroll). Zachovat původní video celé
  a chybu opravit (např. doplnit nohy).
- **Funguje:** autorka generuje v chatu s Argonem ze složeného prvního snímku (`slozit_prvni_snimek.py`), agent pak
  opravuje, co model pokazil. Argon přes API vrací jen text (ai.google.dev, model gemini-4-argon, ověřeno 24. 10. 2026);
  video v chatu dělá Omni, přes API se volá napřímo (~1,02 USD za 10 s, jen na výslovné ano).
- Každé objevení postavy dvakrát (oblečení nahoře i dole, ruce na liště, když už sedí jinde) divák vidí jako „problik“.

## Dvojnice v horní fotce (`vymaz_dvojnice.py`)
Situace: postava vyleze z horní fotky do dolní, model ji ale nechá i nahoře (kolena, ruce na liště).
1. Od kterého snímku mazat: první snímek, kde je **jakákoli část těla na obou místech** (035932: část postavy dvakrát od 144).
   Dívat se na celé snímky, ne jen na pruh nad lištou. Náběh 3 snímky (prolnutí), pak plně do střihu.
2. Čistá deska: fotka bez postavy (AGY úprava, obraz se jinak nemění) namapovaná přes složený první snímek:
   `transformace_ui.py` (SIFT jen na liště a hlavičce, podobnost, chyba < 0,3 px) a mapování výřezu fotky
   (`vypln(..., stred_y=0.75)`) až do zdrojové fotky. Model fotku překreslí o ~10 px delší, proto mapovat ze zdroje.
3. Posun stránky po snímcích: `matchTemplate` lišty a hlavičky proti referenčnímu snímku, subpixel parabolou.
   Desku počítat pro každý snímek s jeho posunem (posunutá hotová deska nechá nahoře nezakryté řádky).
4. Barvy: průměr a rozptyl po kanálech z okrajů pruhu (stolek, záclona), zisk omezit na 0,8–1,25. Regrese po
   pixelech srazila kontrast na 0,3–0,5, protože překreslená fotka nesedí na pixel.
5. Oblast končí na hranách snímku, karty a lišty, takže švy nejsou vidět. Prsty na liště: bílá v prázdném úseku lišty
   (mezi „104“ a „Zobrazit přehledy“) až k okraji karty (prsty sahají +68 px, okraj +73). Bílou dát do desky přes
   celou šířku karty, o použití rozhoduje maska; jinak rozmazaný okraj masky dělá tmavou svislou nebo šedou čáru.
   Nehet u písmene: klíč barvou R − B > 15 (písmo je modré, zůstane).
6. Skládání ve YUV (původní roviny + rozdíl pod maskou, BT.601 tv, barevné značky zdroje smpte170m/bt709).

## Vlastní obličej v první sekundě (`vlastni_oblicej.py`)
Podle referenční fotky člověka, který s tím souhlasí.
Situace: model nakreslil obličej, který skutečnému člověku není podobný, a hlava se v úseku skoro nehýbe.
1. Body YuNet (oči, nos, koutky úst) ve snímcích i v selfie; vyhlazení klouzavým průměrem přes 5 snímků.
2. Podobnost selfie → snímek (`estimateAffinePartial2D`, LMEDS); selfie před zmenšením rozmazat sigma 0,45/měřítko.
3. Maska: elipsa od obočí po bradu, šířka 2,2× vzdálenost očí (s rezervou kolem očí), okraj rozmazaný 0,12×. Vlasy a obrys
   hlavy zůstanou z klipu, proto obličej drží s pohybem.
4. Barvy v Lab: průměr a rozptyl pod maskou, zisk 0,7–1,3. Plně do konce 1. s, prolnutí zpět do snímku 31.
5. Proporce ověřit předem: poměr oči–ústa / vzdálenost očí (selfie a klip se tu lišily o 0,01).

## Ověření (obě opravy)
- Mimo úpravu jen šum x264: |Δ| průměr 0,52, p99.9 6, posun barev 0,04; zvuk md5 shodný se zdrojem.
- Po snímcích kolem začátku mazání zblízka; tmavé zbytky v prázdném úseku lišty = 0 od plného krytí.
- Neklid obličeje po kompenzaci pohybu hlavy: 8,95 proti 10,9 originálu (netřese se).

## Nástroje
- FaceFusion 3.9.1: CUDA 12.8 + cuDNN 9 z pip balíčků `nvidia-*` (běží jen ze své složky, cesty zadávat absolutně).
  `--face-swapper-weight` 0,5 = čistá identita zdroje, 1,0 = zesílená. Na věrnou podobu nestačí (viz výše).
- Omni (`../omni_klip.py`): `--pomer 9:16`, `--konec posledni.jpg` (první a poslední snímek, dva obrázky za sebou).
  Délku nastavit nejde (vždy 10 s); úpravy nahraného videa v EHP Google nepovoluje.
