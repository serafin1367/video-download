# Video Downloader

CLI w Pythonie do pobierania materiałów wideo, do których użytkownik ma uprawnienia. Obsługuje yt-dlp, wykrywanie publicznych strumieni w Chromium, FFmpeg oraz Google Drive (gdown). Nie obsługuje obchodzenia DRM ani ograniczeń dostępu.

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
| `URL` | wymagany | Adres HTTP/HTTPS pojedynczego filmu, pliku, manifestu lub folderu Google Drive. |
| `--engine auto` | auto | Dla drive.google.com wybiera gdown; w pozostałych przypadkach najpierw yt-dlp, następnie Chromium wyłącznie w przypadku obsługiwanego błędu rozpoznawania źródła. Nie ponawia automatycznie po błędzie samego pobierania. |
| `--engine yt-dlp` | — | Używa wyłącznie yt-dlp, bez mechanizmu przeglądarkowego. |
| `--engine browser` | — | Uruchamia Chromium, wykrywa strumienie MP4, WebM, HLS i DASH w odpowiedziach HTTP, a wybrane źródło przekazuje do yt-dlp. |
| `--engine gdown` | automatycznie dla Drive | Pobieranie oryginalnych plików i folderów Google Drive. |
| `--recursive` | wyłączony | Google Drive: uwzględnia podfoldery i zachowuje ich strukturę. |
| `--video-only` | wyłączony | Google Drive: filtruje po rozszerzeniu pliku (np. MP4, MKV, AVI, WebM). |
| `--skip-existing` | wyłączony | Google Drive: pomija istniejące niepuste pliki i próbuje wznowić częściowe transfery. |
| `--height N` | brak limitu | Ogranicza znaną wysokość obrazu do N pikseli, np. 720 lub 1080. Dopuszcza również formaty o nieznanej wysokości. Nie transkoduje filmu. |
| `--format ID` | automatycznie | Identyfikator lub selektor formatu yt-dlp. Nie można łączyć z --height. |
| `--list` | wyłączony | Wyświetla formaty yt-dlp, kandydatów Chromium lub listę plików Google Drive bez pobierania. |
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

## Google Drive

Obsługiwane są pojedyncze pliki oraz adresy folderów (drive.google.com).
Silnik auto wybiera gdown automatycznie. Wymagany jest dostęp do materiału bez logowania i uprawnienie do pobrania. Program nie importuje cookies, nie omija zakazów pobierania ani limitów Google.

Po aktualizacji:

```powershell
git pull
docker compose build
```

Sprawdzenie zawartości folderu bez pobierania filmów:

```powershell
docker compose run --rm downloader "https://drive.google.com/drive/folders/FOLDER_ID" --list --recursive --video-only
```

Pobranie wszystkich plików wideo, również w podfolderach:

```powershell
docker compose run --rm downloader "https://drive.google.com/drive/folders/FOLDER_ID" --recursive --video-only --skip-existing --output "/app/downloads/Nazwa anime"
```

Pojedynczy plik:

```powershell
docker compose run --rm downloader "https://drive.google.com/file/d/FILE_ID/view" --engine gdown --skip-existing --output "/app/downloads/Nazwa anime"
```

Lokalnie użyj tych samych argumentów z `python downloader.py` i ścieżką lokalną, np. `--output "./downloads/Nazwa anime"`.

### Zasady pobierania

- Domyślnie pobierane są wszystkie zwykłe pliki z głównego poziomu folderu. Opcja --recursive uwzględnia podfoldery; gdown może odczytywać ich metadane także bez tej opcji.
- Katalog --output jest katalogiem głównym pobierania. Oryginalne nazwy i względna struktura podfolderów są zachowywane, o ile nazwy są bezpieczne na Windows i Linux.
- --video-only stosuje filtr rozszerzeń, nie analizuje MIME ani zawartości; filmy bez rozpoznawalnego rozszerzenia zostaną pominięte.
- --skip-existing pomija niepuste pliki według ścieżki, bez porównania sum kontrolnych lub rozmiarów z Google Drive. Bez tej opcji istniejący plik powoduje błąd zamiast nadpisania. Puste pliki docelowe należy usunąć ręcznie po sprawdzeniu.
- --list nie pobiera treści filmów ani nie tworzy katalogu docelowego.
- Google Drive zwraca oryginalny plik, bez wyboru jakości i konwersji; --height, --format, --candidate i --headed nie są obsługiwane przez gdown.
- Pobieranie jest sekwencyjne; błędy pojedynczych transferów są podsumowywane, a proces zwraca kod 1, jeżeli którykolwiek transfer się nie uda.
- Parametr resourcekey jest zachowywany w przekazanym URL, lecz gdown 6.4.2 nie przekazuje klucza folderu do własnego mechanizmu listowania. Folder wymagający klucza może nie działać. Należy wtedy skorzystać z oficjalnej metody Google Drive lub poprosić właściciela o odpowiednie udostępnienie; nie usuwaj zabezpieczeń.
- Nie wszystkie typy Google Docs, skróty, foldery i udostępnienia są obsługiwane. Limity lub zmiany Google mogą uniemożliwić pobieranie. Nie zweryfikowano integracyjnie wszystkich wariantów.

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

Testy jednostkowe obejmują rozpoznawanie typów strumieni, walidację URL, wybór formatu, wybór kandydata oraz działanie fallbacku i odmowę przy wykrytej ochronie. Testy Google Drive z mockami obejmują routing, filtrowanie, listowanie, zapis, pomijanie i błędy. Nie zastępują testów integracyjnych pobierania z konkretnego serwisu.
