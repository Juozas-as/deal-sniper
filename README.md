> Šis GitHub įkėlimo variantas jau turi įjungtus skelbiu, autoplius, autogidas ir ss šaltinius. Pilna konkreti diegimo eiga: DIEGIMAS-GITHUB-JUOZAS.md. Tikrų paslapčių šiame aplanke nėra.

# Deal Sniper LT

Privati Python programa telefonų, PlayStation konsolių / priedų ir automobilių pasiūlymams stebėti. Lietuviškas dashboard, Telegram, SQLite istorija ir nemokamo periodinio veikimo debesijoje ruošinys.

**Būsena:** veikianti, vietoje ištestuota pirmoji versija. Ji dar nėra tavo paskyroje įdiegta paslauga. Telegram ir GitHub reikia tavo paskyrų bei nustatymų. Garantijų gauti pirmą skelbimą, parduoti per 1–2 dienas arba uždirbti nėra. Mokamų API kodas nekviečia.

Jei dar neturi GitHub ir Telegram boto, pradėk nuo [instrukcijos nuo nulio](docs/NUO-NULIO.md).

## Greitas paleidimas Windows

Rekomenduojamas Python 3.13 (palaikoma 3.11+). Išarchyvuok projektą ir paleisk `start.bat`. Pirmą kartą reikės interneto priklausomybėms. Atsidaryk [dashboard](http://127.0.0.1:8787). Prisijungimo raktas bus `data/dashboard-token.txt`, nebent pats nustatei `APP_TOKEN`.

Arba PowerShell, projekto kataloge:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock .
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m sniper.cli serve
```

Linux / Raspberry Pi:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock .
cp .env.example .env
.venv/bin/python -m sniper.cli serve
```

Šis paleidimas veikia, kol įjungtas kompiuteris ir procesas. Veikimui išjungus kompiuterį skaityk nemokamos debesijos skyrių žemiau.

## Pirmas naudojimas

1. Dashboard → **Paieškos ir filtrai**. Numatyti iPhone, Samsung Galaxy, PlayStation ir LT / LV automobilių profiliai.
2. Nustatyk kainą nuo–iki. Tuščias laukas reiškia „nėra limito“. Miestų / rajonų sąrašas neribojamas; tuščias reiškia visas šaltinio vietoves. Miestas ir jo rajonas skiriami.
3. Nustatyk markę, modelį, metus, ridą, kurą, pavarų dėžę ir atmetamus žodžius. Nežinomi privalomų filtrų laukai nepraeina filtro.
4. Įklijuok portale suformuotas paieškų nuorodas, geriausia su naujausių skelbimų rikiavimu. Vietiniai filtrai tikrina gautus rezultatus; vienas platus pirmasis puslapis nepadengia viso portalo. Papildomus puslapius galima įrašyti kaip atskirus URL, kurie dalysis tuo pačiu užklausų biudžetu.
5. **Kaštų prielaidos** → patikslink sąnaudas. Pradinės sumos nėra rinkos kainoraštis.
6. **Šaltiniai ir ryšys** → peržiūrėjęs prieigos sąlygas įjunk tinkamus šaltinius. Pagal nutylėjimą jie išjungti.
7. Pirmas sėkmingai užbaigtas kiekvieno profilio / šaltinio rinkimas užpildo bazę be skelbimų pranešimų. Pakeisti filtrai saugiai pradeda naują bazinio rinkimo būseną. Gedimo ir dienos santraukos pranešimai nuo šio nutildymo nepriklauso.

Pradinis minimalus konservatyvus pelnas – **50 EUR prieš mokesčius**, po konfigūruotų kaštų ir rezervų. Minimalus balas pagal nutylėjimą 0: pagrindinis kriterijus yra pelnas, rizika ir pakankami analogai. Pranešimų dienos kvotos nėra; Telegram siuntimo ribos ir eilė vis tiek galioja.

## Telegram: nemokamas prijungimas

1. Telegram programoje atidaryk oficialų `@BotFather`, pasirink `/newbot` ir sukurk botą.
2. Tokeną įrašyk į vietinį `.env` lauką `TELEGRAM_BOT_TOKEN`. Tokeno nesiųsk į chatą, nekelk į GitHub ir nefotografuok ekrano su juo.
3. Projekto kataloge paleisk:

```powershell
.\.venv\Scripts\python.exe -m sniper.cli pair
```

4. Programa parodys vienkartinę `/pair KODAS` žinutę. Parašyk ją **savo botui** privačiame pokalbyje ir pakartok tą pačią vietinę komandą. Ji į `.env` įrašys tavo chat ir naudotojo ID, neatskleisdama tokeno. Poravimo metu nestartuok antro to paties boto poller.
5. Perkrauk programą, parašyk botui `/start`. Dashboard galima užsakyti bandomą pranešimą.

Palaikoma `/add`, `/list`, `/pause`, `/resume`, `/stats`, `/profit`, `/filter`, `/info`, `/check`, `/buy`, `/sell`, `/cost`.

Pavyzdžiai Telegram:

```text
/filter iphones max_price_cents 40000
/filter iphones min_price_cents null
/filter iphones cities ["Vilnius","Kaunas","Mažeikių rajonas"]
/filter cars_lt year_min 2012
/filter cars_lt max_mileage 250000
/filter iphones max_price_cents null
/info 12 {"condition":"working","details_complete":true,"description":"Pardavėjas patvirtino: viskas veikia, baterija 89 %, užraktų nėra"}
/check 12
/buy 12 100
/cost 12 50
/sell 12 200
/profit 7
```

JSON filtrų ir duomenų modelių pinigai yra **centais**. `/buy`, `/sell`, `/cost` sumos yra **eurais**. `/cost` nustato bendrą papildomų išlaidų sumą, ne prideda naują išlaidą. Pakartotas `/buy` nesukuria antro pirkimo.

Mygtukai išsaugo, pradeda kainos stebėjimą, ignoruoja žinomą pardavėjo ID, parodo derybų tekstą arba paprašo tikros pirkimo sumos. Pardavėjui programa pati nerašo. Jei pardavėjo ID nėra, ignoravimo mygtukas aiškiai tai praneša. Garsūs pranešimai siunčiami tik stipriems, mažesnės rizikos kandidatams; faktinį garsą valdo telefonas ir Telegram nustatymai.

## 0 EUR / mėn., kai kompiuteris išjungtas

Praktiškas pradinis variantas – **vieša GitHub saugykla ir standartiniai GitHub Actions vykdymai**. [GitHub dokumentacija](https://docs.github.com/en/actions/concepts/billing-and-usage) nurodo, kad tokie vykdymai viešoms saugykloms nemokami. Šis projektas nenaudoja mokamų larger runners, mokamų API ar artifacts saugyklos būsenai laikyti. Nepasirink mokamų planų / papildomų mokamų resursų. GitHub gali keisti sąlygas ir taikyti paslaugos naudojimo ribas.

Tai **periodinis paleidimas**, ne nuolat veikiantis serveris. Patikros suplanuotos kas 5 minutes, tačiau jos gali vėluoti ar būti praleistos. Po 60 dienų be saugyklos veiklos viešos saugyklos grafikas gali būti išjungtas. To nebandome apeiti dirbtiniais keep-alive pakeitimais. [Grafikų ribos](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule).

### Įdiegimo žingsniai

1. Sukurk nemokamą GitHub paskyrą ir **viešą** saugyklą. Įkelk šio projekto failus su `.github` katalogu. Nekelk `.env`, `data`, tikrų HTML istorijų ar raktų. `.gitignore` juos atmeta.
2. Vietoje sukurk šifravimo raktą:

```powershell
.\.venv\Scripts\python.exe -m sniper.cli state-key
```

3. GitHub → saugykla → Settings → Secrets and variables → Actions → **Secrets**. Sukurk:
   - `TELEGRAM_BOT_TOKEN`
   - `TELEGRAM_CHAT_ID`
   - `TELEGRAM_USER_ID`
   - `STATE_KEY` – sugeneruotas raktas; saugiai išsaugok kopiją.
4. Toje pačioje vietoje **Variables** sukurk `ENABLE_SNIPER=1` ir pirmajam paleidimui `ALLOW_INITIAL_STATE=1`.
5. `config.yaml` nustatyk `enabled_sources`, pvz. `[skelbiu, autoplius, autogidas, ss]`, tik įvertinęs prieigos sąlygas. Nustatyk savo paieškas ir filtrus. Failas viešas: asmeninių duomenų čia nedėk.
6. Actions → **Deal Sniper (free scheduled mode)** → Run workflow. Jei reikia, saugyklos Actions nustatymuose leisk workflow rašyti į turinį; apsaugotos šakos taisyklės turi leisti tik šios būsenos šakos atnaujinimą.
7. Po pirmo sėkmingo paleidimo bus šaka `sniper-state` su vienu **šifruotu** `state.enc`. Nustatyk `ALLOW_INITIAL_STATE=0`, kad dingusi būsena nebūtų tyliai pakeista tuščia baze.
8. Patikrink kito paleidimo sėkmę. Parašyk botui `/stats`. Komandos šiame režime apdorojamos per kitą sėkmingą paleidimą.

Būsena apima SQLite istoriją, profilius, Telegram offset, nutildyto pradinio rinkimo būseną ir pranešimų eilę. Snapshot užšifruojamas ir autentifikuojamas Fernet, suspaudžiamas; sugadintas arba netinkamu raktu šifruotas failas stabdo paleidimą. Du lygiagretūs būsenos rašytojai draudžiami. GitHub šaka saugo tik snapshot, o ne augančią commit istoriją. Pats failo dydis ir atnaujinimo laikas vieši.

**Nekeisk STATE_KEY neperšifravęs esamos būsenos.** Netrink `sniper-state`, jei nenori prarasti istorijos. Jei būsenos išsaugojimas nepavyksta po išsiųsto pranešimo, kitą kartą jis gali pasikartoti – absoliutus exactly-once Telegram pristatymas negarantuojamas.

Kiekvienas vykdymas atlieka tik tuo metu leistiną darbą. Paieškos ir detalių puslapiai dalijasi domenu, todėl daug profilių reiškia retesnį kiekvienos paieškos tikrinimą. Vieno pirmojo puslapio aprėptis nėra viso portalo aprėptis. Naujų skelbimų detalės gauna prioritetą prieš seną eilę; cache ir jau gauti aprašymai pakartotinai naudojami.

**Dashboard GitHub Actions režimu nėra nuolat prieinamas internete.** Filtrus keisk per Telegram arba YAML. YAML taikomas tik pasikeitus jo turiniui, todėl Telegram pakeitimai tarp vykdymų išlieka. Pasikeitęs YAML pakeičia profilių rinkinį. Norėdamas vietoje peržiūrėti debesijos duomenis, sustabdyk cloud vykdymą, atsisiųsk `state.enc`, nustatyk tą patį `STATE_KEY`, vykdyk `restore`, tada paleisk dashboard. Vienu metu nepaleisk dviejų boto egzempliorių. Lokalūs pakeitimai automatiškai į debesiją negrįžta.

Nenutrūkstamam dashboard ir tankesniam planavimui geriau atskiras serveris. Nemokamas debesijos serveris gali reikalauti kortelės patikrai, turėti vietų trūkumą ar būti atšauktas. Šiame pakete mokamo serverio neužsakoma ir 24/7 garantija neteikiama.

## Docker / VPS / Raspberry Pi

```bash
cp .env.example .env
# Įrašyk Telegram nustatymus ir APP_TOKEN (bent 16 simbolių).
docker compose up -d --build
docker compose logs -f --tail=100
```

Docker Compose savaime nesuteikia serverio. Programa bindinama prie serverio localhost; iš VPS pasiek per SSH tunelį `ssh -L 8787:127.0.0.1:8787 user@server` ir atidaryk vietinį 8787 portą. Viešam diegimui reikės HTTPS reverse proxy ir papildomos tinklo prieigos kontrolės. Dashboard raktas yra savininko administratoriaus raktas.

Duomenys saugomi `sniper-data` volume. Backup:

```bash
docker compose exec sniper python -m sniper.cli backup data/backup.db
```

Netrink Docker volume atnaujindamas programą. YAML pakeitimams taikyti esamoje bazėje vykdyk `python -m sniper.cli sync-config`, tada perkrauk. Ši komanda pakeičia profilių rinkinį, jei YAML pasikeitė. Nemontuok realios duomenų bazės vienu metu į kelis rašančius konteinerius.

## Kaip skaičiuojamas pasiūlymas

- Tikslus modelis / talpa / konsolės leidimas; neaiškūs komplektai nevertinami kaip viena standartinė konsolė. Automobiliams, kai duomenų pakanka, grupuojama pagal markę, modelį, metus, variklį, galią, kurą, dėžę, kėbulą ir ridos intervalą.
- Bent 8 palyginami, pilną aprašymą turintys, kaip veikiantys ar kosmetiškai pažeisti deklaruoti objektai iš paskutinių 45 dienų.
- Vienas skelbimas = vienas dabartinės kainos balsas; istorijos įrašai nedaugina imties. Vienodas VIN / nuotraukos URL padeda išvengti dvigubo skaičiavimo. Silpni sutapimai tik parodomi kaip galimi dublikatai.
- Mediana ir MAD išskirčių filtras. Tai **prašomos kainos**, ne patvirtintos pardavimo kainos. Pirminis statistinis modelis nėra išmokytas pardavimo greičio modelis.
- Greitam pardavimui numatyta 85 % medianos, įprastam – 95 %. Tai keičiamas scenarijus, ne išmatuota 1–2 dienų tikimybė.
- Atimama pirkimo kaina, abiejų pusių konfigūruoti mokesčiai, siuntimas, kelionė, laikas, remontas ir rezervai. Konservatyviam pelnui taikoma didesnė remonto riba.
- Nauja paskyra, įtartinas apmokėjimas, neįprastai maža kaina ir kiti signalai rodomi kaip rizika, ne kaip įrodymas, kad pardavėjas sukčius.
- Nepakankami duomenys → nėra tariamai tikslios pelno prognozės ir nėra „super deal“ pranešimo. Galimas pelningas kandidatas su trūkstamais faktais → klausimai patikrai.

`repair_catalog` intervalai pateikiami `[detalės nuo, detalės iki, darbas nuo, darbas iki]` centais. Patvirtink konkrečią sąmatą su meistru. Teksto analizė yra taisyklėmis paremta euristika; ji gali neteisingai suprasti neiginius ar nepaminėtą defektą. Apžiūros ji nepakeičia.

## Portalų patikros ir ribos

2026-11-30 buvo gauti ir vietoje išparsinti vieši penkių portalų paieškų HTML. Skelbiu, Autoplius, Autogidas ir ss.com pateikė kainas; Autosel serverio ItemList pateikė 24 detalių nuorodas be kainų, todėl šis adapteris kainas gauna iš detalių. Išbandyti ir detalių puslapių pavyzdžiai.

Skelbiu, Autoplius, Autogidas ir ss.com robots.txt patikrinti paieškų keliai leido naudojamą agentą. Tai **nesuteikia sutartinio leidimo** ir negarantuoja būsimos prieigos. Autosel robots.txt šioje aplinkoje grąžino HTTP 403: realus variklis tokios prieigos netęs. Prisijungimo, CAPTCHA ir blokavimo neapeiname. Proxy / agentų konfigūracija nėra būdas ignoruoti ribas.

[Vinted sąlygos](https://www.vinted.lt/terms-and-conditions) riboja automatizuotą rinkimą ir apibrėžia asmeninių paskyrų komercinio naudojimo ribas. [Meta paaiškinimas](https://about.fb.com/news/2021/04/how-we-combat-scraping/amp/) nurodo leidimo reikalavimą automatizuotam rinkimui. Šie adapteriai **import-only**, o ne pilni automatiniai scraperiai. Automatinio jų palaikymo ši versija nežada. RSS / el. pašto jungtis nepridėta, nes nepatvirtintas konkretus oficialus srautas ar tavo pašto prieiga.

Nėra mokamos LLM analizės, nuotraukų žalos atpažinimo, interneto atvirkštinės vaizdų paieškos, patikrintos modelių gedimų enciklopedijos ar patikimos sezoninės paklausos prognozės. Nėra mokančių klientų paskyrų / atsiskaitymų. Tai aiškios tolesnio vystymo sritys, o ne paslėptos veikiančios funkcijos.

## Testavimas

```bash
python -m pip install -r requirements-dev.lock -e '.[dev]'
python -m pytest -q
python -m ruff check sniper tests
python -m ruff format --check sniper tests
```

Testai nenaudoja realių portalų ar Telegram. HTML pavyzdžiai sumažinti ir išvalyti. Tikrinami kainų formatai, skirtingi modeliai, struktūros lūžis, neriboti filtrai, sąnaudos, dublikatų imtis, baseline, restart, kainos kritimas, apskaita, autentifikacija, rate limiting, robots, retry ir šifruotos būsenos atkūrimas. Praėję fixture testai nėra gyvos integracijos garantija.

Išgalvota sąsajos demonstracija **atskiroje bazėje**, kad neužterštum tikros istorijos:

```powershell
$env:DATABASE_PATH='data/demo.db'
.\.venv\Scripts\python.exe -m sniper.cli demo
.\.venv\Scripts\python.exe -m sniper.cli serve
```

`demo` nesiunčia pranešimų; įrašai pažymėti DEMO ir turi atskirą palyginimo grupę. Baigęs uždaryk procesą ir kitam paleidimui grąžink `DATABASE_PATH=data/sniper.db`.

## Darbo etapai

Etapų paleidimai, testai ir siūlomi patobulinimai – [docs/ETAPAI.md](docs/ETAPAI.md). Išsami patikros ataskaita – [docs/PATIKRA.md](docs/PATIKRA.md).

Visus pirkimus sprendi pats. Pelno apskaita neprivaloma ir neriboja pirkimo biudžeto. Šiame leidime nėra automatinio pirkimo, mokėjimo ar žinučių pardavėjams siuntimo.

