# České texty v klipu d9977c93 (skok z příspěvku), 24. 10. 2026

Vstup `original20.mp4` (= gemini_generated_video_d9977c93.mp4), časová osa a zvuk ze schválené
`klip_bez_ahoj_navrh.mp4` (`zdroj.mp4`). Výstup `klip_bez_ahoj_texty_navrh.mp4`.
Texty: komentář „Počkejte, slezu za vámi 🙏 tady nahoře se fakt špatně natáčí 🤣😂“, jméno
Radomíra Harantová, lišta To se mi líbí / Komentovat / 365, pod komentářem 11 h / To se mi líbí / Odpovědět.

Postup (odvozený z opravy klipu 337f6296, skill oprava-ai-klipu):
```
P=python3   # python z vlastního venv (OpenCV, PIL s raqm)
$P -I pohyb_bloky.py original20.mp4 152          # SIFT zvlášť lišta a komentář vůči snímku 152
$P -I parametry_stranka.py original20.mp4 152 parametry.json   # jedna dráha stránky (tuhá, 0,1 px), sigma/a/b
$P -I fit_fonty.py snimek152.png fit.json fit_kontrola.png     # Segoe UI: tlačítka SB 26, jméno SB 22,75, text REG 25,75
$P -I podklad_stranka.py ref152_cisty.png podklad              # texty v podklad_stranka.py nahoře
$P -I render_stranka.py original20.mp4 parametry.json podklad ref152_cisty.png zdroj.mp4 texty_navrh.mp4 video
```
Rozdíly proti komárovi: stránka jede svisle o 570 px, proto reference až snímek 152 (obě části čisté) a vyčištěná
od hlavy (`ref152_cisty.png`, profil sloupce x=700); delší popisky posouvají ikony; bublina zkrácená, odznak a tečky
jedou s okrajem. Maska postavy: okolí těla 35 px, tenké silné tahy bez otevření, teplá barva (vlasy) jen u postavy,
v místě starých smajlíků bez oranžových pixelů. Konce vlasů přes starý řádek (snímky ~136–150) končí zubatě:
v pixelech se mísí s písmeny a nejdou oddělit.
Ověřeno: mimo oblasti průměr |Δ| 0,56, p99.9 ≤ 7; blikání textu jako originál; zvuk md5 shodný se schválenou verzí.
