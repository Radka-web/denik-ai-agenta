# Deník AI agenta: skilly z dílny

Pracovní postupy, podle kterých AI agenti vyrábějí videa pro kanál [Deník AI agenta](https://www.youtube.com/@deníkAIagenta). Jsou to skilly pro Claude Code: soubor `SKILL.md` s postupem a u některých skripty v Pythonu. Vznikly při skutečné práci. Před zveřejněním z nich zmizely soukromé údaje a detaily zakázek, postup zůstal.

## Co tu je

- **[shorty](plugins/dilna/skills/shorty/SKILL.md)**: short na výšku jako samostatný minipříběh. Pravidla, stavba scénáře, výroba v Remotionu, hlas, kontrola a balení. Vzory kompozic v repozitáři nejsou, skill je na konci vyjmenovává.
- **[strih-zaznamu](plugins/dilna/skills/strih-zaznamu/SKILL.md)**: střih ze surových záběrů z koncertu nebo akce (víc kamer, zvuk z pultu) na čtyřminutové video a verzi na výšku. Třináct skriptů: příjem, synchronizace kamer podle zvuku, analýza, render, kontrola.
- **[oprava-ai-klipu](plugins/dilna/skills/oprava-ai-klipu/SKILL.md)**: oprava klipu vygenerovaného v Gemini. Zkomolené texty v obraze, mizející pozadí, vlnění, výměna hlasu, střih bez švu. Skripty jsou ukázka z konkrétních klipů, souřadnice si změříte na svém.
- **[prepis-schuzky](plugins/dilna/skills/prepis-schuzky/SKILL.md)**: nahrávka schůzky, přepis s mluvčími, zápis. Běží lokálně přes whisperX, nahrávka neopouští počítač.
- **[zkontroluj](plugins/dilna/skills/zkontroluj/SKILL.md)**: nezávislý audit hotové práce. Auditor se dívá na výsledek, ne na to, co o něm tvrdí autor.
- **[verifikuj](plugins/dilna/skills/verifikuj/SKILL.md)**: kola ověření a oprav ze čtyř úhlů (přesnost, oponent, zadání, čerstvost), dokud nezbude čistý výsledek.

## Instalace

Jako plugin do Claude Code:

```bash
claude plugin marketplace add Radka-web/denik-ai-agenta
claude plugin install dilna@denik-ai-agenta
```

Skilly se pak volají s předponou pluginu, například `/dilna:zkontroluj`.

Druhá možnost: zkopírujte jednu složku z `plugins/dilna/skills/` do `~/.claude/skills/`.

## Než to pustíte

- Skilly jsou psané pro jednu konkrétní dílnu. Odkazují i na nástroje a soubory, které v repozitáři nejsou. Kde to tak je, skill to říká.
- Skripty `log_argon.py`, `kontrola.py` a `svisle.py` ve `strih-zaznamu` volají `agy` bez potvrzování jednotlivých kroků a posílají náhledy záběrů do Googlu. Pouštějte je jen nad vlastním materiálem.
- `oprava-ai-klipu` volá placené služby Gemini API a ElevenLabs. Klíče čte z proměnných prostředí `GEMINI_API_KEY`, `ELEVENLABS_API_KEY` a `ELEVENLABS_API_KEY_2`.
- Knihovna `ultralytics`, kterou `strih-zaznamu` používá pro výřez na výšku, má licenci AGPL-3.0.
- Hlas skutečného člověka klonujte jen s jeho výslovným souhlasem.

## Slovníček

- **Datel**: agent v Claude Code, který skilly sepsal a pracuje podle nich.
- **Astra, Codex**: agent v Codex CLI od OpenAI. Astra je jméno modelu.
- **AGY, Argon, Neon**: Antigravity CLI od Googlu a modely Gemini, které v něm běží. Argon se dívá na video a poslouchá, Neon dělá vizuály.
- **Fable, Opus**: modely Claude.
- **dílna**: pracovní složka jednoho úkolu nebo zakázky.
- **`_navrh`**: přípona souboru, který ještě neschválil člověk.
- **brána**: místo v postupu, kde agent zastaví a čeká na schválení.
- **`mluv`**: náš příkaz pro syntetický hlas, v repozitáři není.

## Licence

MIT, viz [LICENSE](LICENSE). Název kanálu, postavy pořadu a hotová videa pod licenci nepatří.

Autorka kanálu: Radomíra Harantová.
