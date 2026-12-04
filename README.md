# Video Downloader

CLI w Pythonie do pobierania materiałów wideo, do których użytkownik ma uprawnienia. Obsługuje yt-dlp, wykrywanie publicznych strumieni w Chromium oraz FFmpeg. Nie obsługuje obchodzenia DRM ani ograniczeń dostępu.

## Uruchomienie lokalne

Python 3.11+ i FFmpeg w PATH.

```powershell
python -m pip install -r requirements.txt
python -m playwright install chromium
python downloader.py "https://www.cda.pl/video/ID"
```

Linux: w razie potrzeby `python -m playwright install --with-deps chromium`.

## Docker

```sh
docker compose build
docker compose run --rm downloader "https://www.cda.pl/video/ID"
```

Pliki trafiają do `downloads/`. W Dockerze katalog jest montowany z hosta. Na Linuksie utwórz go i uruchom kontener z UID/GID swojego użytkownika, aby uniknąć błędu uprawnień:

```sh
mkdir -p downloads
VIDEO_UID=$(id -u) VIDEO_GID=$(id -g) docker compose run --rm downloader URL
```

W Windows (Docker Desktop) utwórz katalog `downloads` przed uruchomieniem. Aktualizacja zależności: `docker compose build --no-cache` lub lokalnie `python -m pip install --upgrade -r requirements.txt`.

## Parametry programu

Składnia:

```powershell
docker compose run --rm downloader "URL" [OPCJE]
python downloader.py "URL" [OPCJE]
```

| Parametr | Domyślnie | Znaczenie |
|---|---|---|
| `URL` | wymagany | Adres HTTP/HTTPS pojedynczego filmu, pliku lub manifestu. |
| `--engine auto` | auto | Najpierw yt-dlp, następnie Chromium wyłącznie w przypadku obsługiwanego błędu rozpoznawania źródła. Nie ponawia automatycznie po błędzie samego pobierania. |
| `--engine yt-dlp` | — | Używa wyłącznie yt-dlp, bez mechanizmu przeglądarkowego. |
| `--engine browser` | — | Uruchamia Chromium, wykrywa strumienie MP4, WebM, HLS i DASH w odpowiedziach HTTP, a wybrane źródło przekazuje do yt-dlp. |
| `--height N` | brak limitu | Ogranicza znaną wysokość obrazu do N pikseli, np. 720 lub 1080. Dopuszcza również formaty o nieznanej wysokości. Nie transkoduje filmu. |
| `--format ID` | automatycznie | Identyfikator lub selektor formatu yt-dlp. Nie można łączyć z --height. |
| `--list` | wyłączony | Wyświetla formaty yt-dlp lub kandydatów Chromium bez pobierania. |
| `--candidate N` | brak | Wybiera źródło Chromium o numerze N (od 1). Wymusza silnik browser, nie można łączyć z --engine yt-dlp. |
| `--wait N` | 20 | Czas obserwacji ruchu sieciowego po nawigacji, od 1 do 180 sekund; dotyczy Chromium. |
| `--headed` | wyłączony | Wyświetla okno Chromium, umożliwiając ręczne uruchomienie filmu. Wymaga środowiska graficznego; standardowy Docker go nie zapewnia. |
| `--output KATALOG` | downloads | Katalog zapisu. W standardowym Dockerze trwały zapis zapewnia /app/downloads i jego podkatalogi. |
| `-h`, `--help` | — | Wyświetla pomoc i kończy działanie. |

Domyślnie program wybiera najlepsze dostępne wideo i audio według selektora yt-dlp. Przy jednym kandydacie Chromium wybór jest automatyczny, przy kilku program pyta o numer (jeśli terminal jest interaktywny). Numery mogą się zmieniać między uruchomieniami. Kandydat może być reklamą, zwiastunem lub innym materiałem, dlatego przed wyborem sprawdź źródło.

## Przykłady w PowerShell (Docker Desktop)

Pierwsza instalacja:

```powershell
git clone https://github.com/serafin1367/video-download.git
cd video-download
New-Item -ItemType Directory -Force downloads
docker compose build
```

W kolejnych przykładach zastąp ID prawdziwym identyfikatorem materiału, do którego masz uprawnienia.

### 1. Pobranie w najlepszej dostępnej jakości

```powershell
docker compose run --rm downloader "https://www.cda.pl/video/ID"
```

### 2. Ograniczenie jakości do 720p lub 1080p

```powershell
docker compose run --rm downloader "https://www.cda.pl/video/ID" --height 720
docker compose run --rm downloader "https://www.cda.pl/video/ID" --height 1080
```

### 3. Lista formatów yt-dlp i wybór formatu

```powershell
docker compose run --rm downloader "https://www.cda.pl/video/ID" --engine yt-dlp --list
docker compose run --rm downloader "https://www.cda.pl/video/ID" --engine yt-dlp --format 18
```

18 jest jedynie przykładem. Użyj rzeczywistego ID z listy dla danego filmu. ID nie jest numerem kandydata Chromium.

### 4. Analiza przeglądarkowa i wydłużenie czasu detekcji

```powershell
docker compose run --rm downloader "https://www.cda.pl/video/ID" --engine browser --list --wait 60
docker compose run --rm downloader "https://www.cda.pl/video/ID" --engine browser --wait 60
```

Aby jawnie wybrać kandydata, dodaj np. `--candidate 1`. Zwróć uwagę, że ponowne wywołanie wykonuje nową analizę i numer może się zmienić.

### 5. Ręczne uruchomienie odtwarzacza w widocznym Chromium (bez Dockera)

Po lokalnej instalacji Pythona, FFmpeg i zależności:

```powershell
python downloader.py "https://www.cda.pl/video/ID" --engine browser --headed --wait 60
```

### 6. Zapis w podkatalogu i własny katalog hosta

```powershell
docker compose run --rm downloader "https://www.cda.pl/video/ID" --output /app/downloads/filmy
```

Plik będzie dostępny na hoście w `downloads/filmy`. Aby użyć innego dysku, zmień źródło montowania w compose.yaml, np. `"K:/Video:/app/downloads"` (dla Windows). Katalog hosta musi istnieć i mieć odpowiednie uprawnienia. Nie wskazuj ścieżki Windows bezpośrednio w --output wewnątrz linuksowego kontenera.

### 7. Sekwencyjne pobieranie wielu adresów w PowerShell

```powershell
$urls = @("https://example.org/film1.mp4", "https://example.org/film2.mp4"); foreach ($url in $urls) { docker compose run --rm downloader $url; if ($LASTEXITCODE -ne 0) { Write-Warning "Niepowodzenie: $url" } }
```

To przykład z fikcyjnymi adresami; podstaw rzeczywiste adresy. Pętla kontynuuje po błędzie, a program obsługuje pojedynczy URL na wywołanie.

### 8. Pomoc i aktualizacje

```powershell
docker compose run --rm downloader --help
git pull
docker compose build --no-cache
```

## Rozwiązywanie problemów

| Objaw | Zalecane działanie |
|---|---|
| Ekstraktor nie rozpoznaje strumienia | Użyj domyślnego auto lub --engine browser, jeśli materiał jest dostępny bez ograniczeń. |
| Chromium nie wykrył obsługiwanego strumienia | Zwiększ --wait do 60–120; lokalnie sprawdź --headed i uruchom odtwarzacz. |
| Nie wybrano strumienia / numer poza zakresem | Uruchom --engine browser --list, sprawdź źródła i wybierz właściwy numer. |
| Format niedostępny | Wyświetl --engine yt-dlp --list i wybierz poprawny ID lub zrezygnuj z --format. |
| Błąd środowiska lub przeglądarki | Przebuduj obraz lub lokalnie zainstaluj Chromium i sprawdź połączenie. |
| Błąd uprawnień zapisu | Sprawdź montowanie i uprawnienia katalogu downloads oraz UID/GID na Linuksie. |
| Błąd DRM, logowania lub odmowa dostępu | Program nie obchodzi ochrony ani ograniczeń; użyj oficjalnej metody pobierania, jeśli jest dostępna. |
| Pobieranie przerwane | Ponów to samo polecenie; yt-dlp próbuje wznawiać pobieranie, o ile źródło to umożliwia. |

Kody zakończenia: 0 — sukces (również wyświetlenie listy), 1 — błąd działania, 2 — nieprawidłowa składnia CLI, 130 — przerwanie klawiaturą obsłużone przez program.

## Ograniczenia

Brak gwarancji zgodności z każdym filmem CDA lub innym serwisem. Zmiany odtwarzacza, DRM, logowanie, blokady dostępu i krótkotrwałe adresy mogą uniemożliwić pobranie. Program nie obchodzi takich ograniczeń. Bezpośrednie URL plików obsługuje ekstraktor ogólny yt-dlp. Wyjściowy kontener jest preferencyjnie MP4 przy łączeniu, ale format źródłowy może zostać zachowany. Dla strumieni wideo bez audio nie ma gwarancji, że osobna ścieżka audio zostanie wykryta.

## Testy

Uruchom w katalogu repozytorium:

```powershell
python -m unittest discover -s tests -v
```

Testy jednostkowe obejmują rozpoznawanie typów strumieni, walidację URL, wybór formatu, wybór kandydata oraz działanie fallbacku i odmowę przy wykrytej ochronie. Nie zastępują testów integracyjnych pobierania z konkretnego serwisu.
