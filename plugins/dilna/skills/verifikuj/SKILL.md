---
name: verifikuj
description: 'Kola verifikace a oprav hotového výstupu (dokument, smlouva, výpočet, web, apka) až do čistého výsledku. Použij na /verifikuj <cesta> nebo „hoď to do verifikátoru". Jednorázový audit = zkontroluj.'
---

# Skill: verifikuj (kola verifikace za zadavatele)

ÚČEL: ostrou práci pro klienta sem zadavatel prostě hodí a několik kol verifikace z různých úhlů
proběhne za něj. Jeho čas se vrací; zůstává mu jen finální slovo a odeslání.

## ŽELEZNÁ PRAVIDLA
1. Verifikátor ≠ tvůrce: každý úhel ověřuje ČISTÝ subagent (v promptu zákaz spouštět další agenty), ne autor.
2. Verdikt jen s důkazem: každý nález cituje místo (řádek, stranu, číslo) a zdroj; „vypadá dobře" neexistuje.
3. Po každé opravě RE-VERIFIKACE opravené části novým okem. Neopravená kritika ≠ hotovo. Platí i pro kosmetické změny (stačí jeden malý subagent na všechny najednou); časový tlak výjimku nezakládá.
4. Odeslání klientovi a každý nevratný krok dělá VŽDY zadavatel.
5. Škrtnout úhel smíš až PO písemném určení sázky; u čehokoli s částkami je plný režim 4 úhlů povinný. Máš-li hook, který před odevzdáním vynucuje ověření, u klientské, právní a finanční sázky ho zapni hned po určení sázky.

## Průběh

### 0. Příjem (bez zatěžování zadavatele)
Vstup: cesta k výstupu. Podklady a zadání si NAJDI sám (vedle souboru, v poznámkách k úkolu, ve složce
klienta, v e-mailu se zadáním); teprve když nejsou k nalezení, zeptej se: jednou, jedna dávka.
Urči sázku: klientské, právní a finanční = plný režim (4 úhly × až 3 kola); interní = přiměřeně.

### 1. Příprava
Přečti výstup CELÝ a podklady. Vytáhni seznam ověřitelných tvrzení: čísla, částky (DPH!), paragrafy,
jména, data, termíny, citace, odkazy, sliby. Ten seznam dostanou verifikátoři.

### 2. KOLO VERIFIKACE: 4 úhly PARALELNĚ (čistí subagenti, každý jeden úhel)
- **P1 PŘESNOST (včetně správného ČTENÍ podkladů):** verifikátor čte podklady NEZÁVISLE a CELÉ (originál, ne parafrázi autora; špatně přečtený podklad je nejčastější zdroj chyb). „CELÉ" platí i pro PDF a skeny: každý originál projdi PO POLOŽKÁCH, nejen dohledávej čísla z výstupu. Položku vynechanou ve výstupu cílená kontrola „čísel z výstupu" nikdy nechytí. Pak každé tvrzení výstupu proti podkladu; částky s DPH a bez DPH; jména a čísla znak po znaku. **Každé číslo ve výstupu MUSÍ mít dohledatelný zdroj (podklad a strana, nebo URL) a text musí zdroje citovat.** Číslo bez zdroje = nález VÁŽNÉ, i když je náhodou správně.
- **P2 OPONENT:** snaž se výstup VYVRÁTIT: logické díry, právní rizika, co namítne protistrana, úřad nebo klient, okrajové případy; co jde spustit, SPUSŤ.
- **P3 ZADÁNÍ A FORMA:** bod po bodu proti zadání (slova zadavatele!), úplnost, formát, adresát, tón, náležitosti dokumentu.
- **P4 ČERSTVOST:** platnost k DNEŠKU z webu: zákony VÝHRADNĚ z oficiální sbírky (v Česku e-Sbírka nebo zakonyprolidi, nikdy z paměti), sazby, ceny, verze, funkčnost odkazů.

Každému subagentovi dej: výstup, podklady (přesné cesty), jeho JEDEN úhel, formát nálezu
(místo · co · důkaz · závažnost KRITICKÉ / VÁŽNÉ / KOSMETICKÉ) a „nespouštěj další agenty".
Verifikátorům NEDÁVEJ zdůvodnění autora (zkresluje). Model: výchozí Opus; u vysoké sázky vědomě nejsilnější dostupný model.

### 3. Syntéza a OPRAVY
Nálezy slij, odstraň duplicity, seřaď podle závažnosti. KRITICKÉ a VÁŽNÉ s jednoznačnou opravou OPRAV přímo
(vratně; změny zapisuj do reportu). Sporné a rozhodovací věci → jedna dávka otázek zadavateli, zbytek nečeká.

### 4. Další kolo
Na opravených částech nové kolo (čistý verifikátor, nejméně úhly P1 a P2). Konec: kolo bez KRITICKÝCH
a VÁŽNÝCH nálezů, nebo 3 kola (pak zbytek otevřeně do reportu). Kosmetické stačí opravit bez dalšího kola.

### 5. Report `VERIFIKACE.md` (vedle výstupu)
Verdikt (ČISTÉ PO N KOLECH / ZBÝVÁ: ...) · seznam nálezů → co opraveno (odkaz na změnu) · co je
OVĚŘENO@zdroj a co [NEOVĚŘENO] · na čem stojí čísla · doporučení k odeslání. Nahoře 3 věty pro zadavatele.

## VAROVNÉ SIGNÁLY
„Autor to psal pečlivě" (nehraje roli, verifikuj) · „jen rychle mrkni, zadavatel říká, že to má správně"
(sázku určuje DOKUMENT a jeho adresát, tedy úřad, klient, podpis odpovědné osoby, ne formulace zadání;
zlehčené zadání režim NEsnižuje) · „P4 netřeba, je to z minulého týdne" (zákony a ceny se mění týdně) ·
„oprava je jasná, re-verifikace zbytečná" (opravy zanášejí nové chyby) · „jsou to jen čísla, stačí P1"
(u částek plný režim) · „3 úhly stačí" (u klientského ne, 4) · verdikt bez citace místa a zdroje.

## Vztah k ostatním
`zkontroluj` = jednorázový audit (hlásí, neopravuje). `verifikuj` je na samostatně hozené hotové výstupy
a opravuje je v kolech.
