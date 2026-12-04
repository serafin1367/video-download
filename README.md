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

## Opcje

```sh
python downloader.py URL --height 720
python downloader.py URL --list
python downloader.py URL --format 18
python downloader.py URL --engine browser --list
python downloader.py URL --engine browser --candidate 1
python downloader.py URL --engine browser --headed --wait 45
python downloader.py URL --output ./downloads
```

Domyślnie `auto` próbuje yt-dlp, a po niepowodzeniu rozpoznania publicznego materiału uruchamia Chromium. Tryb `browser` wykrywa MP4/WebM oraz manifesty HLS/DASH w odpowiedziach HTTP i przekazuje wybrany adres do yt-dlp. Jeżeli jest kilka kandydatów, wybierz numer; w trybie nieinteraktywnym użyj `--candidate`. Podanie `--candidate` wymusza tryb browser. Numery mogą się zmienić pomiędzy uruchomieniami. Lista kandydatów nie oznacza, że każdy jest właściwym filmem (np. reklamy). `--headed` umożliwia ręczne uruchomienie odtwarzacza lokalnie, nie w domyślnym kontenerze bez ekranu. Nie importujemy cookies ani tokenów autoryzacji z przeglądarki. `--format` dotyczy formatów yt-dlp, `--height` ogranicza znaną rozdzielczość, a nie wymusza transkodowania.

## Ograniczenia

Brak gwarancji zgodności z każdym filmem CDA lub innym serwisem. Zmiany odtwarzacza, DRM, logowanie, blokady dostępu i krótkotrwałe adresy mogą uniemożliwić pobranie. Program nie obchodzi takich ograniczeń. Bezpośrednie URL plików obsługuje ekstraktor ogólny yt-dlp. Wyjściowy kontener jest preferencyjnie MP4 przy łączeniu, ale format źródłowy może zostać zachowany. Dla strumieni wideo bez audio nie ma gwarancji, że osobna ścieżka audio zostanie wykryta.

## Testy

`python -m unittest discover -s tests -v`
