"""Download authorized, accessible video without bypassing access controls."""
import argparse
from dataclasses import dataclass
from pathlib import Path
import re
import sys
import time
from urllib.parse import urlsplit
from drive_downloader import is_drive_url, run_drive


class Blocked(RuntimeError):
    pass


class DiscoveryError(RuntimeError):
    pass


@dataclass(frozen=True)
class Candidate:
    url: str
    kind: str
    referer: str = ""
    user_agent: str = ""


def validate_url(url):
    try:
        p = urlsplit(url)
        if p.scheme not in ("http", "https") or not p.hostname or p.username or p.password:
            raise ValueError()
    except ValueError:
        raise argparse.ArgumentTypeError("Wymagany poprawny adres HTTP/HTTPS bez danych logowania.")
    return url


def media_kind(url, content_type):
    path = urlsplit(url).path.lower()
    mime = content_type.split(";")[0].strip().lower()
    if path.endswith(".m3u8") or mime in (
        "application/vnd.apple.mpegurl", "application/x-mpegurl", "audio/mpegurl", "audio/x-mpegurl"
    ):
        return "HLS"
    if path.endswith(".mpd") or mime == "application/dash+xml":
        return "DASH"
    if path.endswith((".m4s", ".ts", ".m4a", ".aac", ".mp3")):
        return None
    if path.endswith(".mp4") or mime == "video/mp4":
        return "MP4"
    if path.endswith(".webm") or mime == "video/webm":
        return "WebM"
    return None


def blocked_message(message):
    return bool(re.search(
        r"\bdrm\b|widevine|playready|fairplay|login required|log.in|sign.in|"
        r"authentication|unauthorized|forbidden|(?:http error|status code)\s*(?:401|403|451)|"
        r"premium|subscription|members.only|geo.restrict|not available in your country|"
        r"copyright|private video|age.restrict|captcha|paywall|access denied|password.protected|"
        r"not available in your region|not available in your location|rate.limit|too many requests",
        message, re.I))


def format_selector(height, explicit=None):
    if explicit:
        return explicit
    if height:
        return f"bv*[height<=?{height}]+ba/b[height<=?{height}]"
    return "bv*+ba/b"


class SilentLogger:
    def debug(self, msg):
        pass
    def warning(self, msg):
        pass
    def error(self, msg):
        pass


def options(args, candidate=None, probe=False):
    opts = {
        "noplaylist": True,
        "format": format_selector(args.height, args.format),
        "outtmpl": str(Path(args.output).resolve() / "%(title).180B [%(id)s].%(ext)s"),
        "windowsfilenames": True,
        "merge_output_format": "mp4/mkv",
        "retries": 3,
        "fragment_retries": 3,
        "socket_timeout": 20,
        "continuedl": True,
        "overwrites": False,
        "allow_unplayable_formats": False,
        "quiet": probe,
    }
    if probe:
        opts["logger"] = SilentLogger()
        opts["format"] = "bv*+ba/b"
    if candidate:
        opts["http_headers"] = {
            k: v for k, v in (
                ("Referer", candidate.referer), ("User-Agent", candidate.user_agent)
            ) if v
        }
    return opts


def probe_video(url, args, candidate=None):
    from yt_dlp import YoutubeDL
    from yt_dlp.utils import DownloadError
    try:
        with YoutubeDL(options(args, candidate, probe=True)) as ydl:
            info = ydl.extract_info(url, download=False)
    except DownloadError as exc:
        if blocked_message(str(exc)):
            raise Blocked("Materiał niedostępny lub chroniony; nie przechodzę do obejścia.") from exc
        # Fallback only for a genuine extraction failure, not arbitrary errors.
        if re.search(r"no video formats|no formats|unable to extract|unsupported url|"
                     r"no video could be found|no video found|no suitable extractor",
                     str(exc), re.I):
            raise DiscoveryError("Ekstraktor nie rozpoznał strumienia.") from exc
        raise RuntimeError("Błąd yt-dlp podczas analizy. Sprawdź dostępność strony i wersję biblioteki.") from exc
    if not info or info.get("_type") in ("playlist", "multi_video"):
        raise RuntimeError("Podaj adres pojedynczego filmu, a nie playlisty.")
    if info.get("has_drm") is True:
        raise Blocked("Wykryto DRM.")
    formats = info.get("formats") or []
    if formats and all(f.get("has_drm") for f in formats):
        raise Blocked("Wszystkie formaty są chronione DRM.")
    if not formats:
        raise DiscoveryError("Nie znaleziono formatów wideo.")
    return info


def print_formats(info):
    print("Film:", info.get("title", "(bez tytułu)"))
    print("ID       FORMAT   ROZDZIELCZOŚĆ / OPIS")
    for f in info.get("formats", []):
        if not f.get("has_drm"):
            print(f"{str(f.get('format_id', '?')):8} {str(f.get('ext', '?')):8} "
                  f"{f.get('resolution') or f.get('format_note') or '?'}")


def discover_browser(url, args):
    from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout
    found = {}
    protected = False
    access_denied = False

    def encrypted(source):
        nonlocal protected
        protected = True

    def on_response(response):
        nonlocal access_denied
        if response.status in (401, 403, 451) and response.request.is_navigation_request():
            access_denied = True
        if response.status not in (200, 206):
            return
        if urlsplit(response.url).scheme not in ("http", "https"):
            return
        kind = media_kind(response.url, response.headers.get("content-type", ""))
        if kind and response.url not in found:
            headers = response.request.headers
            found[response.url] = Candidate(
                response.url, kind, headers.get("referer", ""), headers.get("user-agent", "")
            )

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=not args.headed)
        try:
            context = browser.new_context()
            context.expose_binding("__videoEncrypted", encrypted)
            context.add_init_script(
                "document.addEventListener('encrypted', () => window.__videoEncrypted(), true);"
            )
            context.on("response", on_response)
            page = context.new_page()
            try:
                page.goto(url, wait_until="domcontentloaded", timeout=30000)
            except PlaywrightTimeout:
                print("Limit nawigacji; sprawdzam już załadowane zasoby.", file=sys.stderr)
            print("Wykrywanie strumieni. W trybie headed możesz nacisnąć Play.", file=sys.stderr)
            deadline = time.monotonic() + args.wait
            while time.monotonic() < deadline:
                if protected or access_denied:
                    raise Blocked("Wykryto chroniony materiał albo odmowę dostępu.")
                for frame in page.frames:
                    try:
                        has_keys = frame.evaluate(
                            """() => Array.from(document.querySelectorAll('video,audio'))
                            .some(v => Boolean(v.mediaKeys))"""
                        )
                        if has_keys:
                            raise Blocked("Wykryto MediaKeys/DRM.")
                        if not args.headed:
                            frame.evaluate(
                                """() => document.querySelectorAll('video').forEach(v => {
                                v.muted = true; if (v.paused) v.play().catch(() => {});
                                })"""
                            )
                    except Blocked:
                        raise
                    except Exception:
                        # Frames may detach during navigation.
                        continue
                page.wait_for_timeout(500)
            if protected or access_denied:
                raise Blocked("Wykryto chroniony materiał albo odmowę dostępu.")
        finally:
            browser.close()
    return sorted(found.values(), key=lambda c: (c.kind not in ("HLS", "DASH"), c.url))


def choose_candidate(candidates, args):
    if not candidates:
        raise DiscoveryError("Chromium nie wykrył obsługiwanego strumienia.")
    for i, candidate in enumerate(candidates, 1):
        p = urlsplit(candidate.url)
        print(f"{i:3}. {candidate.kind:5} {p.hostname}{p.path}")
    if args.list:
        return None
    index = args.candidate
    if index is None:
        if len(candidates) == 1:
            index = 1
        elif sys.stdin.isatty():
            try:
                index = int(input("Numer strumienia: "))
            except (ValueError, EOFError) as exc:
                raise RuntimeError("Nie wybrano poprawnego numeru.") from exc
        else:
            raise RuntimeError("Wybierz strumień przez --candidate NUMER.")
    if not 1 <= index <= len(candidates):
        raise RuntimeError("Numer strumienia poza zakresem.")
    return candidates[index - 1]


def download(url, args, candidate=None):
    from yt_dlp import YoutubeDL
    from yt_dlp.utils import DownloadError
    Path(args.output).mkdir(parents=True, exist_ok=True)
    try:
        with YoutubeDL(options(args, candidate)) as ydl:
            if ydl.download([url]):
                raise RuntimeError("Pobieranie zakończyło się błędem.")
    except DownloadError as exc:
        if blocked_message(str(exc)):
            raise Blocked("Pobieranie niedozwolone lub materiał chroniony.") from exc
        raise RuntimeError("Pobieranie nie powiodło się; plik częściowy może pozostać na dysku.") from exc


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", type=validate_url)
    parser.add_argument("--engine", choices=("auto", "yt-dlp", "browser", "gdown"), default="auto")
    parser.add_argument("--output", default="downloads")
    quality = parser.add_mutually_exclusive_group()
    quality.add_argument("--height", type=int)
    quality.add_argument("--format")
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--candidate", type=int)
    parser.add_argument("--headed", action="store_true")
    parser.add_argument("--wait", type=int, default=20)
    parser.add_argument("--recursive", action="store_true", help="Google Drive: include subfolders")
    parser.add_argument("--video-only", action="store_true", help="Google Drive: filter by video extension")
    parser.add_argument("--skip-existing", action="store_true", help="Google Drive: skip existing nonempty files and resume partial downloads")
    args = parser.parse_args(argv)
    if args.height is not None and args.height < 1:
        parser.error("--height musi być dodatnie")
    if args.candidate is not None and args.candidate < 1:
        parser.error("--candidate musi być dodatnie")
    if not 1 <= args.wait <= 180:
        parser.error("--wait musi być w zakresie 1–180 s")
    if args.engine == "auto" and is_drive_url(args.url):
        args.engine = "gdown"
    if args.engine == "gdown":
        if not is_drive_url(args.url):
            parser.error("--engine gdown wymaga adresu drive.google.com")
        if args.height is not None or args.format is not None or args.candidate is not None or args.headed:
            parser.error("Google Drive pobiera oryginały; opcje jakości i Chromium nie są obsługiwane")
    elif args.recursive or args.video_only or args.skip_existing:
        parser.error("--recursive, --video-only i --skip-existing dotyczą Google Drive")
    if args.candidate is not None and args.engine == "yt-dlp":
        parser.error("--candidate dotyczy trybu browser/auto")
    if args.candidate is not None:
        args.engine = "browser"
    return args


def main(argv=None):
    args = parse_args(argv)
    try:
        if args.engine == "gdown":
            run_drive(args)
            return 0
        if args.engine != "browser":
            try:
                info = probe_video(args.url, args)
            except DiscoveryError as exc:
                if args.engine == "yt-dlp":
                    raise
                print(f"{exc} Uruchamiam Chromium.", file=sys.stderr)
            else:
                if args.list:
                    print_formats(info)
                else:
                    download(args.url, args)
                return 0
        selected = choose_candidate(discover_browser(args.url, args), args)
        if selected is not None:
            probe_video(selected.url, args, selected)
            download(selected.url, args, selected)
        return 0
    except (Blocked, DiscoveryError, RuntimeError) as exc:
        print(f"Błąd: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Przerwano.", file=sys.stderr)
        return 130
    except ImportError:
        print("Zainstaluj zależności: python -m pip install -r requirements.txt", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"Błąd środowiska lub przeglądarki ({type(exc).__name__}). "
              "Sprawdź instalację Chromium i połączenie.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
