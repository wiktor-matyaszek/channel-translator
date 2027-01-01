<div align="center">

<img src="docs/img/hero-pl.svg" alt="Channel Translator: Twój kanał w kilkunastu językach" width="100%">

[![Wersja](https://img.shields.io/github/v/release/wiktor-matyaszek/channel-translator?color=7c3aed&label=wersja)](https://github.com/wiktor-matyaszek/channel-translator/releases/latest)
[![Testy](https://github.com/wiktor-matyaszek/channel-translator/actions/workflows/tests.yml/badge.svg)](https://github.com/wiktor-matyaszek/channel-translator/actions/workflows/tests.yml)
[![Licencja MIT](https://img.shields.io/github/license/wiktor-matyaszek/channel-translator?color=7c3aed&label=licencja)](LICENSE)
![Windows 10 | 11](https://img.shields.io/badge/Windows-10%20%7C%2011-7c3aed)
[![macOS | Linux](https://img.shields.io/badge/macOS%20%7C%20Linux-beta-7c3aed)](mac-linux/README.md)
![Koszt: 0 zł](https://img.shields.io/badge/koszt-0%20z%C5%82-7c3aed)

<a href="https://github.com/wiktor-matyaszek/channel-translator/archive/refs/heads/main.zip"><img src="docs/img/download-pl.svg" alt="Pobierz ZIP" height="56"></a>

🇬🇧 [English version](README.md) · [Strona projektu](https://wiktor-matyaszek.github.io/channel-translator/?lang=pl)

</div>

Darmowe narzędzie, które tłumaczy Twój kanał YouTube na inne języki: **tytuły i opisy**, **napisy** oraz (opcjonalnie) **dubbing Twoim własnym głosem**. Działa na Twoim komputerze (Windows albo [macOS i Linux](#macos-i-linux)), na Twoich własnych, darmowych kluczach Google.

Wrzucasz film, klikasz dwa razy `2 - Translate.bat` i po minucie film ma tytuł i opis w kilkunastu językach. Gdy zmienisz tytuł, kolejne uruchomienie odświeży tłumaczenia.

![Jeden film po polsku przetłumaczony na 12 języków: angielski, hiszpański, portugalski, francuski, niemiecki, włoski, rosyjski, ukraiński, indonezyjski, czeski, słowacki, litewski](docs/img/languages.svg)

**Przed: 1 język**

![YouTube Studio, karta Języki przed Channel Translator: jeden język](docs/img/before.png)

**Po: 13 języków**

![YouTube Studio, karta Języki po Channel Translator: tytuły i opisy w 13 językach, napisy i dubbing w większości z nich](docs/img/after.png)

<sub>YouTube Studio → Języki (puste miejsce między kolumnami przycięte). Dubbing (kolumna Dźwięk) pochodzi z opcjonalnego modułu zaawansowanego.</sub>

**Koszt: 0 zł.** YouTube Data API (darmowe 10 000 jednostek dziennie) i Gemini API (darmowy plan). Zamiast Gemini może tłumaczyć OpenAI, Claude, DeepL albo model lokalny ([Usługi AI](#usługi-ai)).

## Szybki start

1. **Pobierz**: przycisk **Pobierz ZIP** na górze tej strony (albo **Code → Download ZIP**).
2. **Rozpakuj** w stałe miejsce, np. `Dokumenty\ChannelTranslator`. Przed rozpakowaniem kliknij ZIP prawym przyciskiem → **Właściwości** → zaznacz **Odblokuj** → OK. Dzięki temu Windows nie będzie pytał o każdy plik.
3. **Kliknij dwa razy `1 - Setup.bat`.** Kreator zapyta o język (polski, angielski, niemiecki albo hiszpański), a potem poprowadzi Cię krok po kroku:

<p align="center"><img src="docs/img/wizard-pl.svg" alt="Kreator konfiguracji startuje w konsoli Windows: fioletowy baner, wybór języka, potem krok 1 z 5" width="100%"></p>

| Krok | Co się dzieje | Czas |
|---|---|---|
| 1. Dostęp do YouTube | kreator otwiera właściwe strony Google Cloud i mówi, co kliknąć; pobrany plik klienta sam znajduje w folderze Pobrane | ok. 10 min |
| 2. Usługa AI | domyślnie Gemini (darmowe): otwiera AI Studio, wklejasz klucz, kreator go sprawdza. Albo OpenAI, Claude, DeepL, model lokalny; `b` pomija klucz, jeśli wolisz tłumaczyć z asystentem AI | 1 min |
| 3. Ustawienia kanału | 5 pytań: język, języki docelowe, o czym jest kanał, ton, nazwy do pominięcia | 2 min |
| 4. Logowanie | logujesz się w przeglądarce, kreator pokazuje nazwę kanału do potwierdzenia | 1 min |
| 5. Podgląd | tłumaczy najnowszy film bez zapisu na YouTube; jeśli wynik pasuje, zapisuje resztę | 2 min |

Jeśli nie masz Pythona, kreator sam go zainstaluje. Możesz przerwać w dowolnym momencie: po ponownym uruchomieniu kreator pominie to, co już zrobione.

> [!TIP]
> Pojawi się Windows SmartScreen („System Windows ochronił ten komputer”)? Kliknij **Więcej informacji → Uruchom mimo to**. To zwykły skrypt z tego repozytorium; możesz przeczytać jego kod w folderze `app`.

### macOS i Linux

Zamiast plików `.bat` używaj plików z folderu **`mac-linux`**: **`1 - Setup.command`**, a potem na co dzień **`2 - Translate.command`**. Na Macu klikasz je dwa razy, na Linuksie uruchamiasz w terminalu. Reszta tej instrukcji działa tak samo.

- Za pierwszym razem macOS blokuje pliki z internetu. Jak je odblokować: [mac-linux/README.md](mac-linux/README.md).
- Potrzebny jest Python 3.11 lub nowszy. Gdy go brakuje, plik powie, skąd go wziąć.
- Dubbing i automat co 3 godziny działają tylko na Windows. Klucze są w `data/config.toml`, czytelnym tylko dla Twojego konta na komputerze.

> [!NOTE]
> To nowość (beta). Pliki startowe są automatycznie sprawdzane na prawdziwych komputerach z macOS i Ubuntu, ale bez logowania do YouTube. Masz to uruchomione u siebie? [Napisz, jak poszło](https://github.com/wiktor-matyaszek/channel-translator/issues/3).

## Na co dzień

Wrzuć film (najlepiej jako zaplanowany albo niepubliczny, żeby tłumaczenia były gotowe przed premierą) i kliknij dwa razy **`2 - Translate.bat`**. Skrypt sam znajdzie wszystkie filmy, którym czegoś brakuje, i dopisze tłumaczenia, potem zrobi to samo dla playlist oraz nazwy i opisu kanału. Na koniec wyśle gotowe napisy, jeśli jakieś czekają.

> [!NOTE]
> Co 7 dni Google poprosi o ponowne logowanie: przeglądarka otworzy się sama, klikasz konto i **Kontynuuj**.

## Usługi AI

Domyślnie tłumaczy Gemini, za darmo. Inną usługę wybierzesz w kreatorze (`1 - Setup.bat`, krok 2) albo w `data\config.toml` (`[ai] provider`):

| Usługa | Koszt | Warto wiedzieć |
|---|---|---|
| **Gemini** (domyślna) | darmowy plan | jedno zapytanie na film, wszystkie języki naraz |
| **OpenAI** | płatne za użycie (środki na API, osobno od ChatGPT Plus) | kreator pokazuje modele dostępne dla Twojego klucza; zwykle wystarczą tańsze (mini, nano) |
| **Claude** | płatne za użycie (środki na API, osobno od Claude.ai) | domyślny model `claude-opus-5-5`; tańszy ustawisz w `[claude] model`, np. `claude-haiku-5-5` |
| **DeepL** | DeepL API Free: miesięczny limit znaków | tłumaczy dosłowniej; nie korzysta z opisu kanału ani słownika, hashtagi zostawia bez zmian; linki, @wzmianki, znaczniki rozdziałów i nazwy z `do_not_translate` są chronione |
| **Model lokalny** | darmowy, działa na Twoim komputerze | Ollama albo LM Studio (dowolny serwer zgodny z OpenAI), potrzebna mocna karta graficzna; jakość zależy od modelu |

Płatne usługi rozliczają Twoje własne konto: sprawdź aktualne ceny, zanim przetłumaczysz duży kanał.

## Jakie języki wybrać

Nie wiesz? Po zalogowaniu kreator może podpowiedzieć języki na podstawie krajów, z których oglądają Cię widzowie (opcjonalne, ok. 2 minut). Później uruchomisz to w każdej chwili plikiem **`advanced\Suggest languages.bat`**.

- Narzędzie poprosi o włączenie jeszcze jednego darmowego API Google (YouTube Analytics) i o jedno dodatkowe logowanie **tylko do odczytu**. To logowanie nie zapisuje się na dysku.
- Zobaczysz listę z szacowanym udziałem i sam zdecydujesz, co dodać. Bez Twojej zgody nic się nie doda.
- YouTube podaje kraj, a nie język, więc traktuj to jako wskazówkę: część widzów za granicą może już mówić w Twoim języku.

## Raport

Kliknij dwa razy **`3 - Report.bat`**, żeby zobaczyć cały kanał w jednym miejscu: każdy film, playlistę i sam kanał, język po języku. Raport pokazuje, które tłumaczenia napisało narzędzie, które wpisałeś ręcznie, które się odświeżą, bo zmienił się oryginał, oraz gdzie są wgrane napisy i dubbing. Narzędzie otwiera plik `data\report.html` w przeglądarce, niczego nie zmienia na YouTube i zużywa kilka jednostek limitu. Zachowaj oba raporty dla siebie, bo zawierają Twoje tytuły.

W Excelu otwórz plik `data\report.csv`. Każdy film, każda playlista i sam kanał mają osobny wiersz. W kolumnach języków docelowych znajdziesz status tłumaczenia tytułu i opisu (`auto`, `manual`, `stale`, `missing` lub `other`). Dzięki kodowaniu UTF-8 z BOM Excel poprawnie wyświetla polskie litery. W Windows kolumny rozdziela znak z Twoich ustawień regionalnych (przecinek albo średnik), więc plik otworzy się poprawnie po dwukliku. Przed tytułem lub ID, które Excel mógłby odczytać jako formułę, narzędzie dodaje apostrof. Zanim uruchomisz raport ponownie, zamknij plik w Excelu, bo inaczej się nie odświeży.

![Raport tłumaczeń: kafelki z postępem i tabela filmów według języków (dane przykładowe)](docs/img/report-pl.png)

<sub>Przykład na danych przykładowych.</sub>

## Co potrafi

| Moduł | Co robi | Wymaga |
|---|---|---|
| **Tytuły i opisy** | Dopisuje tłumaczenia w polu „Tłumaczenia” każdego filmu, także zaplanowanych i niepublicznych. Zachowuje linki, hashtagi, @wzmianki i znaczniki rozdziałów. | konfiguracja z kreatora |
| **Playlisty i kanał** | To samo dla tytułów i opisów Twoich playlist oraz nazwy i opisu kanału (imię i nazwisko albo nazwa marki zostaje bez zmian). Wyłączysz to wpisem `playlists = false` / `channel = false` w `data\config.toml`. | ustawiony w Studio język oryginału kanału (dla kanału) |
| **Napisy** | Wysyła gotowe pliki `.srt` jako ścieżki napisów. | jak wyżej + pliki SRT |
| **Dubbing** (zaawansowane) | Zamienia przetłumaczone napisy na mowę Twoim głosem, sprawdza każde zdanie, dopasowuje do czasu filmu i miesza z muzyką. | karta NVIDIA, folder `advanced` |

Zasady bezpieczeństwa wbudowane w skrypt:

- Tłumaczeń wpisanych ręcznie nigdy nie rusza.
- Własne tłumaczenie odświeża tylko wtedy, gdy zmienił się oryginał i nikt nie poprawiał wersji obcej w Studio.
- Tagi, kategoria i reszta metadanych zostają nietknięte.
- Po wyczerpaniu darmowego limitu kończy pracę i dokańcza przy kolejnym uruchomieniu.
- Możesz to cofnąć: **`advanced\Undo translations.bat`** usuwa to, co dodało narzędzie, w wybranych językach. Tłumaczenia wpisane albo poprawione przez Ciebie zostają. Kosztuje 50 jednostek na film, tak jak zapis.

## Twoje klucze zostają u Ciebie

To repozytorium **nie zawiera żadnych kluczy**. Każdy użytkownik tworzy własny projekt Google i własny klucz AI. Dlaczego nie wspólne logowanie: wtedy wszyscy dzieliliby jeden dzienny limit YouTube, a autor narzędzia miałby dostęp do Waszych kanałów. Narzędzie łączy się tylko z Google i wybraną usługą AI, bez żadnego serwera pośredniego.

Wszystko, co daje dostęp do Twojego konta, ląduje w jednym folderze: **`data`**. Jest on w całości wykluczony z gita.

> [!WARNING]
> Nie wysyłaj nikomu folderu `data` ani jego plików.

| Co | Co daje | Gdy wycieknie |
|---|---|---|
| `data\client_secret.json` | identyfikuje Twoją aplikację Google | usuń klienta w Google Cloud → Klienci i uruchom ponownie `1 - Setup.bat` |
| `data\token.json` | **zarządzanie Twoim kanałem** | od razu: https://myaccount.google.com/permissions → usuń dostęp aplikacji, potem usuń plik |
| klucz Gemini (zmienna `GEMINI_API_KEY` w Windows; macOS i Linux: `data/config.toml`) | korzystanie z Twojego limitu Gemini | usuń klucz w https://aistudio.google.com/apikey i uruchom ponownie `1 - Setup.bat` |
| klucz OpenAI / Claude / DeepL (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `DEEPL_API_KEY`) | **wydawanie Twoich płatnych środków** | usuń klucz w panelu tej usługi i uruchom ponownie `1 - Setup.bat` |

## Wymagania

- Windows 10 lub 11 albo macOS / Linux (beta, [zobacz wyżej](#macos-i-linux)).
- Konto Google z kanałem YouTube.
- Python 3.11+ (na Windows kreator zainstaluje go sam, jeśli go brak).
- Do dubbingu: Windows i karta NVIDIA z CUDA (sprawdzone na RTX 3060 12 GB; na mniejszej pamięci nie testowano).

## Pomoc asystenta AI

Masz Claude Code, Cursor, Codex albo Copilot? Otwórz ten folder w swoim narzędziu i napisz: **„Pomóż mi skonfigurować Channel Translator według AGENTS.md”**. Asystent wyjaśni każdy krok, sprawdzi, co jest już zrobione, i pomoże przy błędach. Nie wklejaj mu żadnych kluczy: kreator prosi o nie w swoim oknie.

**Bez klucza Gemini?** W kroku 2 kreatora wpisz `b` i tłumacz z asystentem: wklej link do filmu i napisz **„Przetłumacz ten film według AGENTS.md”**. Asystent napisze tłumaczenia tytułu i opisu, pokaże Ci je i wyśle przez narzędzie (`2 - Translate.bat --translations`, [AGENTS.md, punkt 4](AGENTS.md#4-translating-titles-and-descriptions-yourself-no-gemini--tłumaczenie-tytułów-i-opisów-bez-gemini)), więc ręczne tłumaczenia są bezpieczne. Każdy film to osobna prośba w czacie zamiast jednego kliknięcia dla całego kanału.

## Napisy

Pliki: `data\captions\<ID filmu>\<język>.srt` (ID to 11 znaków z linku po `v=` albo `/shorts/`). `2 - Translate.bat` po tytułach wysyła brakujące ścieżki. Jedna ścieżka kosztuje 400 jednostek limitu, więc dziennie wchodzi ok. 24; resztę dośle kolejne uruchomienie. Zmieniony plik `.srt` skrypt podmienia, a języka z ręcznymi napisami w Studio nie rusza. Napisy w języku oryginału domyślnie nie są wysyłane (YouTube robi automatyczne).

Skąd wziąć napisy:

1. **Oryginał** (np. `pl.srt`): eksport z programu do montażu, pobrane napisy z YouTube Studio albo z transkryptu słowo po słowie:
   ```powershell
   app\.venv\Scripts\python.exe app\captions.py --from-transcript C:\sciezka\transcript.json --video ID_FILMU
   ```
2. **Tłumaczenia** (`en.srt`, `de.srt`…): przetłumacz plik oryginału, zachowując **tę samą liczbę napisów i te same czasy**. Najprościej poprosić asystenta AI; gotowy opis zadania jest w [AGENTS.md](AGENTS.md#3-translating-captions--tłumaczenie-napisów).

Formaty: folder [examples](examples).

## Dubbing (zaawansowane)

Dla każdego filmu powstają pliki `data\dubbing\Short-<tytuł>\en.mp3`, `es.mp3`, `fr.mp3`, `it.mp3`, `pt.mp3`, `ru.mp3`, `de.mp3`: Twój głos w obcym języku, dopasowany do czasu filmu i zmiksowany z muzyką.

> [!IMPORTANT]
> **Używaj wyłącznie własnego głosu albo głosu osoby, która się na to zgodziła.** Sprawdź też aktualne zasady YouTube dotyczące treści zmienionych lub syntetycznych.

Wszystkie pliki są w folderze `advanced`:

<details>
<summary>Krok po kroku (6 kroków)</summary>

1. **`Install dubbing.bat`**: instaluje Pythona 3.12, ffmpeg i modele (jednorazowo, ok. 10 GB).
2. Nagraj 10-20 s swojego głosu (bez muzyki i pogłosu) i zapisz jako `data\voice_sample.wav`.
3. Przygotuj napisy oryginału i tłumaczeń (sekcja wyżej).
4. **`Video list for dubbing.bat`**: tworzy `data\captions\videos.json` z tytułami i długościami. Opcjonalnie dopisz każdemu filmowi `"project"`: folder z `renders\*_sfx.wav` (muzyka i efekty bez głosu). Bez tego plik ma sam głos, a YouTube przy dubbingu odtwarza tylko wgraną ścieżkę, więc film straci muzykę.
5. **`Generate dubbing.bat`**: generuje brakujące pliki (gotowe pomija). Raport jakości zdań: `data\dubbing\_work\<ID>\<język>_report.json`.
6. **`Upload dubbing.bat`**: otwiera stronę **Języki** filmu w Studio i kopiuje ścieżkę mp3 do schowka. W wierszu języka: **Dodaj** w kolumnie dubbingu → **Ctrl+V** → **Enter** → **Opublikuj**. W oknie skryptu: **Enter** = wgrane, **s** = pomiń plik, **f** = pomiń film, **q** = koniec. Skrypt niczego nie klika za Ciebie, więc nie łamie regulaminu YouTube.

</details>


Automat co 3 godziny: `advanced\Auto-translate every 3h - ON.bat` (wyłączenie: `... - OFF.bat`). W trybie testowym raz w tygodniu trzeba się ponownie zalogować; do tego czasu automat stoi.

## Limity

| Usługa | Darmowy limit | Co to oznacza |
|---|---|---|
| YouTube Data API | 10 000 jednostek dziennie; zapis tytułów i opisów filmu = 50, ścieżka napisów = 400 | ok. 200 filmów albo ok. 24 ścieżki napisów dziennie |
| Gemini API | zmienia się; stan na listopad 2026: Flash ok. 20 zapytań dziennie, Flash-Lite ok. 500. Aktualne wartości w AI Studio | jedno zapytanie na film, wszystkie języki naraz |

Limit YouTube resetuje się o 9:00 czasu polskiego. Duży kanał przy pierwszym przejściu potrzebuje kilku dni.

## Problemy

<details>
<summary>Najczęstsze problemy i rozwiązania</summary>

| Objaw | Rozwiązanie |
|---|---|
| `Error 403: access_denied` przy logowaniu | konto nie jest na liście użytkowników testowych: `1 - Setup.bat`, krok 1.4 |
| „Google nie zweryfikował tej aplikacji” | normalne, to Twoja aplikacja: **Zaawansowane → Otwórz Channel Translator** |
| „To konto Google nie ma kanału” | uruchom `1 - Setup.bat` i przy logowaniu wybierz konto (albo kanał) z filmami |
| „YouTube Data API v3 nie jest włączone” | `1 - Setup.bat`, krok 1.2 |
| „Klucz Gemini jest nieprawidłowy” / „… odrzucił klucz” | `1 - Setup.bat`, krok 2 poprosi o nowy klucz |
| „Nie mogę połączyć się z modelem lokalnym” | uruchom Ollamę albo LM Studio z załadowanym modelem i spróbuj ponownie |
| „brak środków” / „limit” z OpenAI, Claude albo DeepL | doładuj środki w Billing tej usługi albo poczekaj na odnowienie miesięcznego limitu |
| „Dzienny limit… wyczerpany” | normalne przy zaległościach; reszta przy kolejnych uruchomieniach |
| „język domyślny filmu to en, a nie pl” | film ma w Studio inny język; skrypt celowo go pomija |
| cokolwiek innego | szczegóły są w `data\logs\channel-translator.log`; pokaż ten plik asystentowi AI albo zgłoś problem (Issues), **wycinając z niego tytuły, jeśli są prywatne** |

</details>


## Ustawienia ręcznie

<details>
<summary>Plik ustawień, kody języków, komendy dla zaawansowanych</summary>

Kreator zapisuje ustawienia w `data\config.toml`. Możesz je edytować w Notatniku albo uruchomić `1 - Setup.bat` ponownie (krok 3 zapyta, czy zmienić). Wzór z opisem każdego pola: [app/config.example.toml](app/config.example.toml).

Kody języków to kody YouTube, np. `en`, `de`, `es`, `fr`, `it`, `pt`, `pt-PT`, `uk`, `cs`, `sk`, `lt`, `ru`, `id`, `nl`, `sv`, `ja`, `ko`, `zh-CN`, `zh-TW`, `ar`, `hi`, `tr`, `ro`, `hu`.

Komendy dla zaawansowanych (w folderze projektu):

| Komenda | Co robi |
|---|---|
| `"2 - Translate.bat" --dry-run --limit 2` | podgląd dwóch filmów do `data\preview`, nic nie trafia na YouTube |
| `"2 - Translate.bat" --video ID` | tylko jeden film (ID zaczynające się od `-`: `--video=-abc123`) |
| `"2 - Translate.bat" --video ID --force` | jeden film od nowa, także istniejące języki (nadpisuje ręczne!) |
| `"2 - Translate.bat" --verbose` | szczegółowy log |

</details>


## Struktura folderu

<details>
<summary>Co jest w którym pliku i folderze</summary>

| Ścieżka | Co to |
|---|---|
| `1 - Setup.bat` | kreator konfiguracji |
| `2 - Translate.bat` | codzienne tłumaczenie |
| `3 - Report.bat` | raport tłumaczeń kanału (`data\report.html`, `data\report.csv`) |
| `advanced\` | podpowiedź języków, cofanie, dubbing i automat |
| `mac-linux\` | te same pliki startowe dla macOS i Linuksa |
| `app\` | kod programu (Python) |
| `data\` | **Twoje** ustawienia, klucze, napisy, dubbing; tworzony przy konfiguracji, nigdy nie trafia do gita |
| `examples\` | przykładowe formaty plików |
| `tests\` | testy automatyczne (udawany YouTube i usługi AI, bez kluczy) |
| `AGENTS.md` | instrukcja dla asystentów AI |

</details>


Aktualizacja: pobierz nowy ZIP i rozpakuj w to samo miejsce, nadpisując pliki. Folder `data` zostaje nietknięty.

## Współpraca

Zgłoszenia błędów, pomysły i pull requesty są mile widziane: zobacz [CONTRIBUTING.md](CONTRIBUTING.md). Małe zadania na pierwszy wkład mają etykietę [good first issue](https://github.com/wiktor-matyaszek/channel-translator/labels/good%20first%20issue). Testy działają bez kluczy Google: `pip install -r tests/requirements.txt`, potem `python -m pytest tests`.

## Licencja

MIT, patrz [LICENSE](LICENSE). Projekt nie jest powiązany z Google ani YouTube. Korzystając z YouTube Data API, akceptujesz [Warunki korzystania z usług interfejsu API YouTube](https://developers.google.com/youtube/terms/api-services-terms-of-service).
