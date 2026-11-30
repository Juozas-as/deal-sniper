# Patikros ataskaita

Patikros atliktos 2026-11-30–2026-12-01 vietinėje Windows aplinkoje. Tai pirmos versijos patikros, o ne ilgalaikio gamybinio veikimo garantija.

## Python 3.13 patikra

Python 3.13.18: **54 testai praėjo**. Testai tikrina normalizavimą, adapterių HTML parsavimą, kainas ir filtrus, pelno / remonto skaičiavimą, dublikatų imtį, SQLite būseną, pradinio rinkimo nutildymą, kainos kritimą, faktinę apskaitą, pardavėjo stebėtą istoriją, web autentifikaciją, Telegram savininko kontrolę, pavėluotus callback, robots, rate limiting, retry, sesijos slapukų atkūrimą ir šifruotus snapshot.

## Python 3.11 patikra

Python 3.11.18 su `requirements-dev.lock`: **tie patys 54 testai praėjo**.

Abiejose aplinkose išorinė Starlette biblioteka pateikė perspėjimą apie būsimą TestClient perėjimą nuo httpx prie httpx2. Tai priklausomybės deprecation perspėjimas, ne testų klaida. Vykdomos programos HTTP klientas ir Telegram naudoja httpx.

## Statinė patikra

Ruff kodo patikra ir formatavimo patikra praėjo. `node --check sniper/static/app.js` sintaksės patikra praėjo. Python wheel paketas sėkmingai surinktas; į jį įtraukti dashboard HTML, CSS ir JavaScript.

## Naršyklės patikra

Chromium be UI, 1440 × 1000 ir 390 × 844 dydžiai:

- Prisijungimas ir pasiūlymų kortelės.
- 11 miestų / rajonų pridėjimas vienam profiliui.
- 500 EUR limito išsaugojimas ir patikra vėl atidarius profilį.
- Kainos limito ir vietovių išvalymas į „be limito / visos vietos“.
- Skelbimo detalių ir skaičiavimo atidarymas.
- Telefono vaizde nėra horizontalaus puslapio perslinkimo.
- JavaScript vykdymo klaidų neužfiksuota.

Pridėtos desktop ir mobile peržiūros yra su aiškiai pažymėtais išgalvotais DEMO įrašais. Jos nerodo realių pelningų pasiūlymų ar prijungto Telegram.

## Tikrų HTML pavyzdžių patikra

Viešų paieškų HTML gauti 2026-11-30 ir išparsinti vietoje. Tai vieno atsakymo pavyzdžiai, ne viso portalo nuskaitymas.

| Šaltinis | Perskaityti paieškos įrašai / nuorodos | Detalių pavyzdys |
|---|---:|---|
| Skelbiu.lt | 13 kainas turinčių kortelių | Kaina ir 1206 aprašymo simboliai |
| Autoplius.lt | 20 kortelių | Kaina ir 316 aprašymo simbolių |
| Autogidas.lt | 20 kortelių | Kaina ir 342 aprašymo simboliai |
| Autosel.lt | 24 ItemList detalių nuorodos, be kainų | JSON-LD kaina ir aprašymas |
| ss.com | 29 pardavimo kortelės | Kaina ir aprašymas; ridos patikslinimas iš detalių |

Žymimi nežinomi laukai: ne visi portalai viename puslapyje pateikia patikimą pardavėjo ID, paskyros amžių, paskelbimo laiką ar VIN. Tokie laukai nepakeisti spėjimais. Ss.com aprašymo ištrauka gali apimti specifikacijų lentelę; komplektacijos žymėjimas automatiškai nevertinamas kaip patvirtintas faktas.

Robots.txt patikra su programos agentu: Skelbiu, Autoplius, Autogidas ir ss.com patikrinti paieškos keliai leido agentą; Autosel grąžino 403. Tikras variklis pastaruoju atveju prieigos netęs. Robots leidimas nėra portalo sutartinis leidimas. Paieškos URL ir sąlygas reikia tikrinti prieš įjungiant šaltinį.

## Būsenos ir Git šakos patikra

Testuotas šifruoto SQLite snapshot sukūrimas ir atkūrimas į naują bazę. Išliko skelbimai, pranešimų eilė, Telegram offset ir baseline. Netinkamas raktas bei sugadintas ciphertext nepakeičia esamos bazės.

Vietinėse laikinose Git saugyklose patikrinta workflow naudojama būsenos publikavimo schema: pirmas snapshot, pakartotinis atnaujinimas su `force-with-lease`, vieno commit istorija ir teisingas failo atkūrimo kelias.

## Dar nepatikrinta gyvoje paskyroje

- Telegram API su tavo tikru botu ir realus pranešimo pristatymas.
- GitHub Actions vykdymas tavo saugykloje, Secrets ir faktinis grafiko dažnis.
- Ilgalaikis adapterių stabilumas, užklausos iš GitHub IP adresų, jų blokavimo tikimybė.
- Docker build ir konteinerio veikimas: šioje aplinkoje Docker runtime nebuvo.
- Raspberry Pi / ARM aparatinė aplinka.
- Vertinimų tikslumas ir realus pardavimo greitis: nėra patvirtintų sandorių istorijos.

## Aiškios leidimo ribos

Vinted ir Facebook palaiko rankinį importą. LLM, žalos atpažinimas, atvirkštinė interneto vaizdų paieška, patvirtinta žinomų automobilių gedimų bazė, paklausos prognozė ir mokančių klientų paskyros neįgyvendinti. Programos nereikia pristatyti kaip šias galimybes jau turinčio komercinio produkto.


2026-12-01 pridėta ir abiejose Python aplinkose patikrinta /status komanda. Debesijos pirmo įjungimo pranešimas įrašomas į patvarią eilę; gyvas GitHub vykdymas dar neatliktas.
