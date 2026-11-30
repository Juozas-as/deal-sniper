# Telegram jau veikia: perkėlimas į nemokamą GitHub vykdymą

Tavo saugykla: https://github.com/Juozas-as/deal-sniper

Ši instrukcija skirta etapui po sėkmingo vietinio `/stats` atsakymo. GitHub pakeitimai už tave dar neatlikti. Paruoštas atskiras švarus paketas `deal-sniper-github.zip` su aplanku `GITHUB-IKELTI`.

## 1. Sustabdyk vietinį botą

PowerShell lange, kuriame veikia programa ir matosi `Uvicorn running`, paspausk **Ctrl+C**. Palauk, kol grįš `PS C:\Users\PC\Downloads\deal-sniper>` įvedimo eilutė. Nevykdyk `serve` dar kartą, kol naudoji tą patį botą debesijoje.

Vietinė programa ir debesijos programa neturi vienu metu skaityti to paties boto Telegram komandų. Naršyklės dashboard kortelę gali uždaryti.

## 2. Paruošk ketvirtą slaptą reikšmę

Jau turi tris Telegram reikšmes `.env` faile. Ketvirta reikšmė `STATE_KEY` skirta tavo istorijai užšifruoti prieš ją saugant viešos saugyklos atskiroje šakoje.

Tame pačiame PowerShell lange vykdyk po vieną komandą:

```powershell
cd "C:\Users\PC\Downloads\deal-sniper"
```

```powershell
& ".\.venv\Scripts\python.exe" -c "from dotenv import dotenv_values,set_key; from cryptography.fernet import Fernet; p='.env'; v=dotenv_values(p); k=v.get('STATE_KEY') or Fernet.generate_key().decode(); Fernet(k.encode()); set_key(p,'STATE_KEY',k); print('STATE_KEY paruostas .env faile')"
```

Komanda išsaugo raktą `.env` faile, nerodo jo ekrane ir nekeičia jau esančio galiojančio rakto. Sėkmingas tekstas: `STATE_KEY paruostas .env faile`.

Atidaryk nustatymus:

```powershell
notepad .env
```

Palik Notepad atidarytą, kad galėtum kopijuoti reikšmes į GitHub Secrets. Failo nefotografuok ir nesiųsk į chatą. Neįkelk jo kaip paprasto failo į GitHub.

## 3. Įkelk švarų kodą

1. Atsisiųsk ir išarchyvuok `deal-sniper-github.zip`.
2. Atidaryk aplanką **GITHUB-IKELTI**. Jo viduje turi matytis `sniper`, `.github`, `config.yaml`, `pyproject.toml` ir kiti projekto failai. Jame nėra tikro `.env`, `.venv` ar tavo duomenų bazės.
3. Chrome atidaryk https://github.com/Juozas-as/deal-sniper .
4. Jei saugykla tuščia, mėlyname „Quick setup“ bloke spausk **uploading an existing file**. Jei jau yra failų, naudok **Add file → Upload files**.
5. File Explorer lange aplanko **GITHUB-IKELTI viduje** paspausk **Ctrl+A**. Nutempk pažymėtus failus ir aplankus į GitHub įkėlimo puslapį.
6. Kelk aplanko turinį, ne ZIP failą ir ne išorinį `GITHUB-IKELTI` aplanką.
7. Apačioje įrašyk commit tekstą, pavyzdžiui `Add Deal Sniper cloud setup`, ir spausk **Commit changes**. Jei klausia, pasirink pagrindinę `main` šaką.
8. Patikrink Code skiltį: `pyproject.toml` ir `config.yaml` turi būti iškart saugyklos šaknyje, o `.github/workflows` turi turėti `sniper.yml` bei `tests.yml`.

Įkeliamas tik paruoštas švarus kodas. Tavo senas Downloads programos aplankas po susiejimo turi paslaptis, todėl viso jo į GitHub netempk. Failų įkėlimas per naršyklę pats neapsaugo pagal `.gitignore`.

## 4. Įrašyk keturias GitHub Secrets

Atidaryk saugyklos **Settings → Secrets and variables → Actions → Secrets**:

https://github.com/Juozas-as/deal-sniper/settings/secrets/actions

Kiekvienai iš šių keturių reikšmių atlik tuos pačius veiksmus:

1. Spausk **New repository secret**.
2. Į **Name** įrašyk tikslų pavadinimą iš lentelės.
3. Į **Secret** įklijuok atitinkamą reikšmę iš tavo Notepad atidaryto `.env`.
4. Spausk **Add secret**.

| Name | Ką kopijuoti iš `.env` |
|---|---|
| `TELEGRAM_BOT_TOKEN` | Tavo veikiantis boto tokenas |
| `TELEGRAM_CHAT_ID` | Po susiejimo įrašytas pokalbio ID |
| `TELEGRAM_USER_ID` | Po susiejimo įrašytas naudotojo ID |
| `STATE_KEY` | 2 žingsnyje paruoštas šifravimo raktas |

Kopijuok **tik reikšmę po `=`**. Nekopijuok lauko pavadinimo, lygybės ženklo ar reikšmę supančių viengubų / dvigubų kabučių. Pavyzdžiui, iš `TELEGRAM_CHAT_ID='123456789'` reikėtų kopijuoti tik `123456789` (šis skaičius yra pavyzdys, ne tavo ID).

Pabaigoje sąraše turi būti keturi tikslūs pavadinimai. GitHub išsaugotų slaptų reikšmių nerodo – tai normalu. `APP_TOKEN` ir `GITHUB_TOKEN` šiam režimui kurti nereikia. Papildomo mokamo API rakto nereikia.

## 5. Įrašyk dvi Variables

Toje pačioje Actions nustatymų vietoje spausk **Variables**, ne Secrets:

https://github.com/Juozas-as/deal-sniper/settings/variables/actions

Spausk **New repository variable** ir sukurk:

| Name | Value |
|---|---|
| `ENABLE_SNIPER` | `1` |
| `ALLOW_INITIAL_STATE` | `1` |

Kiekvieną kartą spausk **Add variable**. Reikšmė yra vienas skaitmuo `1`, ne `true`. `ALLOW_INITIAL_STATE` pakeisime po pirmo sėkmingo paleidimo.

## 6. Paleisk pirmą vykdymą

1. Saugyklos viršuje spausk **Actions**.
2. Kairėje pasirink **Deal Sniper (free scheduled mode)**.
3. Jei GitHub prašo įjungti workflow, įjunk šios saugyklos Actions.
4. Spausk **Run workflow**, pasirink `main`, tada žalią **Run workflow**.
5. Atidaryk naują vykdymą ir jo `monitor` darbą. Palauk, kol bus žalia varnelė.
6. Telegram turėtum gauti vienkartinį pranešimą **„☁️ Deal Sniper paleistas GitHub debesijoje“**. Pristatymui reikia galiojančių keturių Secrets ir Telegram pasiekiamumo.

Pirmas vykdymas gali dar nesurinkti skelbimų: šaltinio robots.txt patikra taip pat naudoja užklausų biudžetą. Bazė pradžioje užpildoma tyliai. Žalia varnelė nepatvirtina kiekvieno portalo prieigos: ją rodo `/status`.

Workflow faile jau yra tik šiam vykdymui reikalinga `contents: write` teisė šifruotai būsenai išsaugoti. Pagal nutylėjimą nekeisk visos saugyklos teisių į platesnes. Jei žingsnis **Persist authenticated encrypted state** pateiks `403`, atsiųsk jo klaidos tekstą be paslapčių; tikrinsime konkrečias Actions / šakos taisykles.

## 7. Apsaugok istoriją nuo atsitiktinio atkūrimo į tuščią bazę

Po sėkmingo pirmo vykdymo:

1. Code skiltyje šakų pasirinkime turi atsirasti **sniper-state**.
2. Pasirink ją. Turi būti **state.enc**, o ne atvira `.db` ar `.env`.
3. Grįžk į Settings → Secrets and variables → Actions → **Variables**.
4. Prie `ALLOW_INITIAL_STATE` spausk redagavimo pieštuką, pakeisk `1` į **`0`**, išsaugok.
5. `ENABLE_SNIPER` palik **`1`**.

`STATE_KEY` nekeisk ir išsaugok saugią jo kopiją. Šaka `sniper-state` nėra programa: kodo šaka tebėra `main`. Netrink būsenos šakos.

## 8. Patikrink antrą vykdymą ir Telegram

Dar kartą Actions paleisk tą patį workflow rankiniu būdu. Patikrink, kad žingsnis **Restore encrypted persistent state** ir visas darbas sėkmingi.

Telegram savo botui parašyk:

```text
/status
```

Tada:

```text
/list
```

Debesijos režimu komanda apdorojama per kitą sėkmingą workflow vykdymą. Ji gali neatsakyti iškart. Rankinis workflow paleidimas leidžia nelaukti suplanuoto paleidimo.

`/status` turi rodyti **GitHub Actions**, įjungtus šaltinius ir jų patikrų laikus. Pirmi „dar nebuvo“ įrašai gali būti normalūs, kol pildoma bazė ar galioja užklausų limitas. Pasikartojantis HTTP 403 / CAPTCHA reiškia ribojimą – jo neapeiname.

## 9. Kas nustatyta šiame pakete

- Skelbiu: iPhone, Samsung Galaxy, PlayStation konsolės / žaidimai / pulteliai.
- Autoplius ir Autogidas: automobiliai Lietuvoje.
- ss.com: automobiliai Latvijoje.
- Kainos pagal nutylėjimą neribotos, vietovės neribotos, minimalus konservatyvus pelnas 50 EUR prieš mokesčius.
- Autosel išjungtas dėl anksčiau gauto robots.txt HTTP 403. Facebook ir Vinted – rankinis importas.
- Vienas bendras domeno užklausų biudžetas; daugiau profilių ir detalių puslapių reiškia retesnį kiekvienos paieškos tikrinimą. Nežadama tikrinti visų portalo skelbimų ar visų profilių kas 5 minutes.
- Prieš įjungiant patikrink šaltinių naudojimo sąlygas. Robots.txt leidimas nėra sutartinis leidimas.

## 10. Filtrai per Telegram

Komandas siųsk po vieną. Pinigų filtrai yra centais: `50000` = 500 EUR.

```text
/filter iphones max_price_cents 50000
```

```text
/filter samsung max_price_cents 40000
```

```text
/filter playstation max_price_cents 40000
```

```text
/filter cars_lt max_price_cents 500000
```

```text
/filter cars_lv max_price_cents 500000
```

Tai tik keičiamų limitų pavyzdžiai, ne privalomos rekomenduojamos pirkimo sumos. „Be limito“:

```text
/filter cars_lt max_price_cents null
```

Keli miestai / rajonai:

```text
/filter iphones cities ["Vilnius","Kaunas","Klaipėda","Mažeikių rajonas","Kretingos rajonas"]
```

Visos vietovės:

```text
/filter iphones cities []
```

Kiti automobilių filtrai:

```text
/filter cars_lt year_min 2012
```

```text
/filter cars_lt max_mileage 250000
```

```text
/filter cars_lt brands ["Toyota","Volkswagen"]
```

```text
/filter cars_lt brands []
```

Pokyčiai taikomi tik nurodytam profilio ID. `/list` parodo profilius. `/pause` sustabdo rinkimą, `/resume` jį tęsia. `/stats` rodo istoriją. `/help` – komandas. Pakeisti paieškos filtrai pradeda naują tylų bazinį rinkimą.

## Kas gali atrodyti kaip problema

| Požymis | Ką tikrinti |
|---|---|
| Workflow `Skipped` | Variable `ENABLE_SNIPER` turi būti `1` |
| `Missing repository secret` | Trūksta nurodyto Secret arba jo pavadinimas netikslus |
| Fernet key klaida | `STATE_KEY` turi būti tik raktas, be kabučių ar `STATE_KEY=` |
| Pirmajame paleidime „State unavailable“ | Pirmajam paleidimui `ALLOW_INITIAL_STATE=1`; po jo `0` |
| Vėlesniame paleidime „State unavailable“ | Netrink istorijos ir neįjunk tuščios bazės – patikrink šaką / klaidą |
| Telegram 401 | Netinkamas, pakeistas ar ne taip nukopijuotas tokenas |
| Telegram 409 | Tą patį botą naudoja dar vienas procesas; sustabdyk vietinį botą |
| Rašai /status, atsakymo nėra iškart | Debesija skaito komandas tik per vykdymą; patikrink Actions arba paleisk rankiniu būdu |
| /stats rodo skelbimų, bet nėra deal pranešimų | Gali nepakakti tinkamų analogų, pelno arba privalomų duomenų |
| HTTP 403 / robots / CAPTCHA | Šaltinis riboja prieigą; neveiksmingų užklausų nedažnink |

## Nemokamo režimo ribos

GitHub standartiniai vykdymai viešose saugyklose šiuo metu nemokami. Čia naudojamas `ubuntu-latest`, ne mokamas larger runner, ir nėra mokamų AI API. Grafikas suplanuotas kas 5 minutes, tačiau GitHub gali vėluoti ar praleisti vykdymus. Po 60 dienų be saugyklos veiklos viešos saugyklos grafikas gali būti išjungtas. Nuolat veikiantis internetinis dashboard šiuo režimu neteikiamas.

Oficialūs šaltiniai:

- https://docs.github.com/en/actions/concepts/billing-and-usage
- https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule
- https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets
- https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-variables

