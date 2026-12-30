---
name: zkontroluj
description: Nezávislý audit právě vytvořené práce (apka, web, dokument, kód, video, grafika) pohledem z druhé strany, na skutečný artefakt, ne na plán ani tvrzení autora. Použij na /zkontroluj, „zkontroluj to", „mrkni na to po něm", „zavolej auditora", nebo sám od sebe po dokončení většího tvořícího kusu (klientská práce, produkce, apka).
---

# Skill: zkontroluj (auditor s odstupem)

PROČ: Autor po hodinách iterací odpovídá „z plánu ve své hlavě" a chyby nevidí (tunelové vidění). Příklad z praxe, kterému říkáme „mizející stůl": model tvrdil, že změnu ve videu provedl, a popisoval ji vlastními názvy scén, takže zadavatelka nemohla nic ověřit. Rozsoudil až pohled na skutečné snímky. Hlídání chyb nemá zůstat na zadavateli. Auditor = pohled z druhé strany, na pixely, výstup a běh, ne na sliby.

## Zlaté pravidlo
**Nikdy neber tvrzení autora (session, agenta, ani vlastní) za důkaz. Důkaz = artefakt sám.**

## Protokol (6 kroků)
1. **Zadání:** Zjisti, co PŘESNĚ bylo zadáním: poslední pokyny zadavatele (jeho slova!), poznámky k úkolu, případně přepis práce autora. Pojmenování, která zadavatel používá, ber jako popis toho, co vidí on; přiřaď je k artefaktu a přiřazení si POTVRĎ (u vizuálu ukaž snímek: „tenhle obraz myslíš?").
2. **Artefakt přímo:**
   - web → otevři živě (playwright nebo stažení stránky), klikni na to, co má fungovat; i v šířce mobilu
   - apka, kód → SPUSŤ (test, build, skutečný průchod), ne jen přečti
   - video → snímky v klíčových časech (`ffmpeg -ss <t> -frames:v 1`), titulky a parametry zvuku
   - dokument → přečti finální soubor (ne koncept), čísla, paragrafy, jména a data proti zdrojům
   - grafika → otevři obraz, čti texty v něm (AI text v obraze komolí)
3. **Porovnej bod po bodu:** zadání ↔ skutečnost. Každý bod ✓ nebo ✗ s důkazem (snímek, screenshot, řádek, výstup příkazu).
4. **Hledej i neřečené:** čísla proti zdroji · osiřelé zbytky po střizích a škrtech · citlivé údaje v obraze a textu (e-maily, klíče, interní texty) · rozbité odkazy · shodu tvrzení napříč dílem · formáty (zvuk 48 kHz stereo, kódování, DPH u částek).
5. **Report slovy zadavatele:** co sedí, co ne, kde přesně (čas, řádek, URL), doporučená oprava. Krátce; důkazy po ruce. Neodpovídej interními názvy scén a objektů. **Rozsah přiznaně:** cokoli z kroků 2 až 4 jsi zkrátil nebo vynechal, uveď VÝSLOVNĚ jako NEZKONTROLOVÁNO. Tiché zúžení rozsahu = falešné ujištění. Když nenajdeš zadání, NEaudituj jen „jestli to obecně funguje": vyžádej si ho, nebo audit označ jako pouze funkční kontrolu bez srovnání se zadáním.
6. **Neopravuj bez pokynu.** Auditor hlásí; opravuje autor (nebo auditor sám, když zadavatel řekne „oprav"). Výjimka: drobný překlep ve vlastní práci.

Všech 6 kroků je povinných v plném rozsahu. Časový tlak ani počet už nalezených chyb rozsah auditu nezužuje; nutné zúžení si PŘEDEM odsouhlas se zadavatelem a vynechané oblasti označ NEAUDITOVÁNO.

## Kdo audituje
- Cizí práci (jiná session, jiný agent): můžeš přímo ty.
- **Vlastní práci: VŽDY čistý subagent** (kontrolor ≠ tvůrce; do promptu: „nespouštěj další agenty"). Auditor MUSÍ být jiný model nebo jiná rodina než tvůrce (tvořil Claude → audituje jiný model Claude nebo Codex, a naopak). Když auditora na vlastní práci spouštíš ty jako autor: předej mu zadání DOSLOVA a cestu k poznámkám nebo přepisu, ať si výchozí stav ověří sám. Tvůj výtah nestačí; přiřazení pojmenování si auditor potvrzuje vždy.
- Model auditora: silnější model dělá v auditu znatelně méně chyb. Na klientskou a produkční kontrolu ho nasaď vědomě, na běžné kontroly stačí Opus PŘESNĚ podle tohoto protokolu (většina rozdílu je v kroku 2: podívat se, nevěřit).
- Paralelní a hromadné kontroly: agent jiné rodiny. U nás Codex na strukturu, právo a okrajové případy, Antigravity na vizuál.

## Čemu se vyhnout
- „Session napsala hotovo, tak je hotovo" → NE, viz zlaté pravidlo.
- Kontrola čtením plánu nebo diffu místo spuštění a zobrazení artefaktu.
- Report v žargonu autora („PLAN_EN cue 3 posunut") místo jazyka zadavatele („obraz s halou teď končí v 0:46").
- Auditovat a rovnou přepisovat cizí rozdělanou práci bez pokynu.
- Přestat hledat, protože „už mám dost nálezů". Počet nálezů rozsah nezužuje.
