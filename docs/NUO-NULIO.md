# Pradžia be GitHub paskyros ir Telegram boto

Programą jau turi projekto pakete. Toliau reikia susikurti dvi tavo valdomas paskyras / prieigas. Kūrėjo, hostingo ar AI prenumeratos šiam variantui nereikia.

## 1. Nemokama GitHub paskyra

Atidaryk [GitHub registraciją](https://github.com/signup), susikurk asmeninę paskyrą ir patvirtink el. paštą. Pasirink nemokamą planą. Registracijos instrukcija: [GitHub dokumentacija](https://docs.github.com/en/account-and-profile/how-tos/account-management/creating-an-account-on-github).

Tada sukurk naują saugyklą, pvz. `deal-sniper`, su **Public** matomumu. Viešas bus kodas ir YAML paieškų konfigūracija. Tokenai ir tavo istorija neturi būti keliami kaip paprasti failai.

## 2. Nemokamas Telegram botas

Savo Telegram paskyroje atidaryk oficialų [@BotFather](https://t.me/BotFather). Parašyk `/newbot`. Suteik botui pavadinimą, tada laisvą naudotojo vardą, besibaigiantį `bot`.

BotFather pateiks tokeną. Išsaugok jį saugiai savo kompiuteryje, įrašyk į projekto `.env`, lauke `TELEGRAM_BOT_TOKEN`. Tai slapta reikšmė, leidžianti valdyti tavo botą. Nesiųsk jos į šį chatą ar į viešą saugyklą. [Oficiali Telegram instrukcija](https://core.telegram.org/bots/features#creating-a-new-bot).

## 3. Susiek savo Telegram ID

Pirmiausia paleisk vietinę programą pagal pagrindinį README. Projekto kataloge terminale vykdyk:

```powershell
.\.venv\Scripts\python.exe -m sniper.cli pair
```

Ji parodys `/pair KODAS`. Parašyk būtent šią žinutę savo naujam botui, tada pakartok vietinę `pair` komandą. `.env` atsiras `TELEGRAM_CHAT_ID` ir `TELEGRAM_USER_ID`. Kol poruoji, neturi veikti kitas to paties boto egzempliorius.

## 4. Įkelk programos kodą

GitHub saugykloje naudok „Add file → Upload files“. Įkelk **projekto aplanko turinį į saugyklos šaknį**, ne ZIP failą ir ne papildomą išorinį aplanką. Šaknyje turi būti `pyproject.toml`, `config.yaml`, `sniper/` ir `.github/workflows/`.

Nekelk `.env`, `data/`, `.venv/`, `build/`, `*.egg-info/` ar realių duomenų bazių. Naudok švarų pristatytą ZIP paketą; jis šių failų neturi. Pradžioje gali įkelti kodą prieš nustatydamas paslaptis: automatinis stebėjimas neįsijungs, kol nenustatysi `ENABLE_SNIPER=1`.

[GitHub failų įkėlimo instrukcija](https://docs.github.com/en/repositories/working-with-files/managing-files/adding-a-file-to-a-repository).

## 5. Nustatyk paslaptis ir įjunk grafiką

Tiksli keturių Secrets ir dviejų Variables instrukcija yra pagrindinio README skyriuje „0 EUR / mėn., kai kompiuteris išjungtas“. Paslapčių turinį įrašyk **GitHub Secrets**, o ne į `config.yaml`.

Paieškų šaltiniai pagal nutylėjimą išjungti. Po sąlygų peržiūros įrašyk pasirinktus šaltinius `config.yaml`, nustatyk kainas ir vietoves. Įjungus workflow, pirma patikra užpildys bazę be senų skelbimų pranešimų. Pelnui vertinti dar reikės sukaupti analogų.

## Ką turėsi pabaigoje

- Programą, kurią periodiškai paleidžia GitHub, nepriklausomai nuo tavo kompiuterio.
- Pranešimus į tavo Telegram, kai yra pakankamai duomenų ir pasiūlymas atitinka filtrus.
- Šifruotą istoriją ir Telegram komandomis valdomus filtrus.
- Vietinį dashboard detalesnei peržiūrai; nuolatinis internetinis dashboard į GitHub Actions režimą neįeina.

Nemokamo grafiko tikslumas ir nenutrūkstamas veikimas negarantuojami. Dabartinės nemokamų standartinių viešų saugyklų vykdymų sąlygos ir apribojimai susieti pagrindiniame README.

