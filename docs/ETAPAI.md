# Etapai, paleidimas ir tolesnis vystymas

Visos komandos vykdomos projekto kataloge, aktyvavus Python aplinką. Windows vietoje `python` galima naudoti `.venv\Scripts\python.exe`. Bendra diegimo ir Telegram prijungimo instrukcija yra README.

## a. Karkasas, Telegram ir SQLite

Sukurta konfigūracijos validacija, patvari kainų istorija, tylus pradinis rinkimas, pranešimų eilė, Telegram savininko kontrolė, komandos ir inline mygtukai. Yra savininko poravimas vienkartiniu kodu, kasdienė suvestinė, sveikatos endpointai ir gedimo / atkūrimo pranešimai.

Paleidimas: `python -m sniper.cli serve`. Telegram: `python -m sniper.cli pair`, vadovaujantis README. Patikra: `python -m pytest tests/test_engine.py tests/test_web_telegram.py tests/test_state.py -q`.

Tolesni patobulinimai: nepriklausomas išorinis neveikimo stebėjimas; SQLite migracijų registras augant schemai; atskiri naudotojai ir jų teisės prieš mokamą produktą.

## b. Skelbiu.lt ir Autoplius

Sukurti atskiri paieškų ir detalių adapteriai. Dabartinių kainų selektoriai atskiriami nuo paskolos įmokų / kainos pokyčio procentų. Išsaugoti išvalyti tikrų HTML kortelių pavyzdžiai. Skelbiu pardavėjo ID gaunamas tik esant aiškiai pardavėjo profilio nuorodai.

Paleidimas: peržiūrėjus sąlygas įjungti atitinkamus šaltinius dashboard; paleisti serverį arba `once`. Patikra: `python -m pytest tests/test_adapters.py -q`. Gyva prieiga ir leidimas turi būti tikrinami atskirai nuo fixture testų.

Tolesni patobulinimai: konkretesnės paieškos pagal kategorijas ir modelius; papildomi įvairių kategorijų HTML pavyzdžiai; pardavėjo ir paskelbimo laiko ištraukimas ten, kur tai aiškiai pateikiama.

## c. Autogidas, Autosel ir ss.com

Sukurti atskiri adapteriai. ss.com rida iš tūkstančių konvertuojama į kilometrus; supirkimo skelbimai atmetami. Autosel paieškos ItemList naudojamas nuorodoms surasti, o kainoms reikia detalių puslapių. Autosel robots.txt šioje aplinkoje grąžino 403; automatinis rinkimas tokiu atveju sustoja.

Paleidimas: pasirinkti šaltinius ir paieškų URL. `python -m sniper.cli once` atlieka tik leistiną, tuo metu suplanuotą darbą. Patikra: adapterių ir transporto testai.

Tolesni patobulinimai: Latvijos miestų normalizavimas; LT / LV transporto, registravimo ir kitų konkrečių importo sąnaudų profiliai; sutartinė prieiga šaltiniams, kurie riboja automatizavimą.

## d. Vinted

Šiame leidime – rankinis vieno skelbimo ar JSON importas. Pilnas automatinis rinkimas neįjungtas dėl Vinted prieigos ir naudojimo sąlygų. Tai funkcijos apribojimas, ne tariamai veikiantis scraperis.

Paleidimas: dashboard → „Pridėti skelbimą“ → Vinted arba `python -m sniper.cli import FAILAS.json`. Nuoroda turi priklausyti Vinted.lt. Patikra: importo API ir import-only adapterio testai.

Tolesni patobulinimai: autorizuotas duomenų tiekimas; oficialaus pranešimo importas, jei tam yra prieinamas tinkamas kanalas; atskiri pirkimo ir pardavimo mokesčių profiliai pagal šalį ir sandorį.

## e. Vertinimas, remontas ir pelnas

Sukurta palyginamų objektų mediana su išskirčių filtru, konservatyvus perpardavimo scenarijus, remonto detalių ir darbo intervalai, rizikos signalai, derybų tekstas ir pardavėjo atsakymų papildymas. Yra pirkimo / pardavimo apskaita, savaitės ir mėnesio realizuotas pelnas bei ROI. Naudotojo kapitalo limitas nereikalaujamas.

Paleidimas: kaupti realią istoriją arba naudoti atskirą demonstracinę bazę. `python -m sniper.cli demo` skirtas tik išgalvotai demonstracijai. Patikra: `python -m pytest tests/test_valuation.py tests/test_engine.py -q`.

Tolesni patobulinimai: konkretaus modelio meistrų sąmatų katalogas; prognozių kalibravimas su tavo patvirtintais pardavimais; patikimai išmatuotas pardavimo laiko ir sezoninės paklausos modelis sukaupus duomenis.

## f. Dashboard

Sukurta lietuviška, telefonui pritaikyta sąsaja: paieškos, kainų intervalai, neribotas vietovių pasirinkimas, skelbimų kortelės, išsamus vertinimas, istorija, šaltinių būsena, duomenų papildymas ir apskaita. Dashboard saugomas savininko raktu, pagal nutylėjimą pasiekiamas tik localhost.

Paleidimas: `python -m sniper.cli serve`; adresas `http://127.0.0.1:8787`. Patikra: API testai ir atlikta Chromium desktop / mobile patikra. GitHub Actions režimas neteikia nuolat veikiančio web serverio.

Tolesni patobulinimai: patogesnis būklės klausimynas vietoje išplėstinio JSON; atskiri išsaugoti filtrų vaizdai; serverio HTTPS ir kelių naudotojų prieiga prieš viešą paslaugą.

## g. Facebook

Šiame leidime – rankinis skelbimo / JSON pateikimas. Prisijungimo sesijų, CAPTCHA ar nedokumentuotų Marketplace endpointų automatizavimo nėra. Derybų žinutę išsiunčia pats naudotojas.

Paleidimas: dashboard → „Pridėti skelbimą“ → Facebook. Patikra: source URL validacijos, importo ir import-only adapterio testai.

Tolesni patobulinimai: leidimą turinti integracija; naudotojo teisėtai pateikiamų pranešimų importas; patogesnis skelbimo duomenų pateikimas iš telefono.

## Nemokamo vykdymo paketas

Paruoštas GitHub Actions grafikas, šifruotas SQLite snapshot, būsenos atkūrimas prieš darbą, vieno rašytojo kontrolė ir atskiras testų workflow. Diegimas į tikrą paskyrą dar neatliktas. Docker taip pat paruoštas, bet šioje aplinkoje Docker runtime nebuvo, todėl konteinerio build ir ARM veikimas nepatikrinti.

Tolesni patobulinimai: realus pirmas diegimas su savininko GitHub / Telegram paskyromis; nepriklausomas grafiko neveikimo perspėjimas; migracija į nuolatinį serverį, jei nemokamo grafiko delsa netenkina.

