---
name: prepis-schuzky
description: Přepis nahrávky schůzky (čeština, více mluvčích) do textu a strukturovaný zápis. Použij, když zadavatel řekne „přepiš schůzku", „přepiš nahrávku", „udělej zápis z nahrávky" nebo pošle audio soubor (m4a, mp3, wav, opus). Lokální linka whisperX na GPU, nahrávka neopouští počítač.
---

# PŘEPIS SCHŮZKY: nahrávka → přepis s mluvčími → zápis

Linka: whisperX (faster-whisper large-v3, FP16, CUDA) ve venv `~/.venvs/whisperx`. Ověřeno v červenci 2026 na skutečné češtině: asi 17× rychleji než reálný čas, devadesátiminutová schůzka trvá 5 až 6 minut.

## 1. Vstup (kde je nahrávka)
1. Cesta přímo od zadavatele (zpráva, nahraný soubor).
2. Sdílená složka, kam chodí nahrávky z mobilu (např. Google Disk přes `rclone lsf`). Po zpracování přesuň originál do podsložky `zpracovano/`.
3. Pracovní složka `prepis-<nazev>/` s datem v názvu. Nahrávku tam ZKOPÍRUJ, originál nikdy neměň.

Před spuštěním se zeptej JEDNOU souhrnně (pokud to neplyne ze zadání): kdo byl na schůzce (jména na jmenovky mluvčích) a k čemu zápis bude (interní poznámka, nebo výstup pro klienta).

## 2. Přepis (jádro)
```bash
# HF_TOKEN = token Hugging Face z proměnné prostředí
~/.venvs/whisperx/bin/whisperx <soubor> \
  --model large-v3 --language cs \
  --diarize --hf_token "$HF_TOKEN" \
  --compute_type float16 \
  --output_dir prepis --output_format all
```
- Výstupy v `prepis/`: `.json` (slova s časy a mluvčím), `.txt`, `.srt`, `.vtt`.
- Znáš-li počet mluvčích, přidej `--min_speakers N --max_speakers N` (zlepší rozlišení mluvčích).
- Bez jmenovek mluvčích (rychlé, monolog): vynech `--diarize`.
- Dlouhá nahrávka (přes 2 h): rozřež `ffmpeg -ss <start> -t <délka>`, zpracuj po částech, slep.
- Spouštěj na pozadí a výstup netahej do kontextu. Čti až hotové soubory.

## 3. Zápis (výstup pro zadavatele): ZAPIS.md
- **Hlavička:** datum schůzky, účastníci (SPEAKER_00 → jméno podle kontextu nebo zadání; nejsi-li si jistý, nech SPEAKER_XX a označ to), délka nahrávky.
- **Shrnutí** (5 až 10 vět).
- **Dohody** (co bylo dohodnuto; podstatné formulace doslova).
- **Úkoly** (kdo → co → do kdy; když termín nezazněl jasně: `[NEOVĚŘENO: termín]`).
- **Otevřené body**, tedy co čeká na rozhodnutí.
- **Čísla, částky, jména, IČO: doslova z přepisu, NIKDY neopravuj.** Když nesedí, označ `[zkontrolovat v nahrávce ~MM:SS]` (časy jsou v .srt a .json).
- Zápis ulož do složky klienta nebo projektu, jedna cesta, žádné kopie. Plný přepis (PREPIS.txt) vedle, do zprávy jen zápis.

## 4. Pravidla
- **Klientská nahrávka NIKDY do cloudového přepisu** (žádné API) bez výslovného pokynu zadavatele. Lokální linka je zvolená schválně kvůli důvěrnosti.
- U výstupu pro klienta po dokončení spusť skill `zkontroluj`.
- Nahrávání schůzky a souhlas účastníků je věc zadavatele. Ty zpracováváš, co ti předá.

## Na co si dát pozor
- **Rozlišení mluvčích:** whisperX používá model `pyannote/speaker-diarization-community-1`, který má na Hugging Face podmínky k odsouhlasení. Odsouhlas je na webu modelu účtem, ke kterému patří token. Chyba 401 nebo 403 „gated repo" u jiného modelu znamená totéž: odsouhlasit podmínky toho modelu.
- **WSL + RTX 4060 8 GB:** CUDA FP16 funguje bez ladění (ověřeno v červenci 2026). Když dojde paměť grafiky, protože vedle běží jiný proces: `--compute_type int8_float16`.
- **Formáty z mobilu** (m4a, aac, opus) zvládá whisperX přímo přes ffmpeg. Neobvyklý kontejner převeď předem: `ffmpeg -i vstup -ar 16000 -ac 1 out.wav`.
- Živé diktování řeší jiné nástroje (na Windows např. Handy). Tenhle skill je na soubory.

## Zdroje
- whisperX: https://github.com/m-bain/whisperX (čeština má vestavěný model pro zarovnání `comodoro/wav2vec2-xls-r-300m-cs-250`)
- Rychlost whisper large-v3 podle grafické karty: https://gigagpu.com/whisper-large-v3-rtf-by-gpu/
