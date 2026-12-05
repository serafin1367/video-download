"""Download accessible Google Drive files using gdown's public API."""
from dataclasses import dataclass
from pathlib import Path, PureWindowsPath
import re
import sys
from urllib.parse import parse_qs, urlsplit

VIDEO_EXTENSIONS = frozenset({
    ".mp4", ".mkv", ".webm", ".avi", ".mov", ".m4v", ".wmv",
    ".mpg", ".mpeg", ".ts", ".m2ts", ".flv", ".3gp", ".ogv", ".asf", ".vob", ".rmvb"
})


def is_drive_url(url):
    return urlsplit(url).hostname == "drive.google.com"


def is_folder_url(url):
    return bool(re.search(r"/folders/[^/]+", urlsplit(url).path))


@dataclass(frozen=True)
class DriveFile:
    id: str
    relative: Path
    target: Path
    url: str = ""


def safe_relative(name):
    # Reject paths that could escape the output directory on either OS.
    raw = str(name).replace("\\", "/")
    parts = raw.split("/")
    if any(not p or p in (".", "..") for p in parts):
        raise RuntimeError("Niebezpieczna ścieżka Google Drive.")
    if PureWindowsPath(raw).drive or any(
        re.search(r'[<>:"|?*\x00-\x1f]', p)
        or p.endswith((" ", "."))
        or PureWindowsPath(p).is_reserved()
        for p in parts
    ):
        raise RuntimeError("Nazwa pliku niezgodna z bezpiecznym zapisem Windows/Linux.")
    return Path(*parts)


def checked_target(root, relative):
    target = root / relative
    if not target.resolve().is_relative_to(root):
        raise RuntimeError("Ścieżka wychodzi poza katalog docelowy.")
    # Do not follow symbolic links when writing or skipping files.
    if any((root / Path(*relative.parts[:i])).is_symlink()
           for i in range(1, len(relative.parts) + 1)):
        raise RuntimeError("Odmowa zapisu przez dowiązanie symboliczne.")
    return target


def plan_files(entries, root, args, folder):
    result = []
    seen = set()
    for entry in entries:
        relative = safe_relative(entry.path)
        if folder and not args.recursive and len(relative.parts) != 1:
            continue
        if not folder and len(relative.parts) != 1:
            raise RuntimeError("Niepoprawna nazwa pojedynczego pliku.")
        if args.video_only and relative.suffix.lower() not in VIDEO_EXTENSIONS:
            continue
        target = checked_target(root, relative)
        key = relative.as_posix().casefold()
        if key in seen:
            raise RuntimeError("Niejednoznaczne, powtarzające się nazwy plików: " + str(relative))
        seen.add(key)
        result.append(DriveFile(entry.id, relative, target, "" if folder else args.url))
    return result


def run_drive(args):
    import gdown
    root = Path(args.output).resolve()
    folder = is_folder_url(args.url)
    if "resourcekey" in parse_qs(urlsplit(args.url).query):
        print("Uwaga: gdown może nie obsługiwać folderów/plików wymagających resourcekey.", file=sys.stderr)
    common = dict(use_cookies=False, timeout=(15, 60))
    try:
        if folder:
            entries = gdown.download_folder(url=args.url, output=str(root),
                                            skip_download=True, quiet=True, **common)
        else:
            entry = gdown.download(url=args.url, skip_download=True, quiet=True, **common)
            entries = [entry] if entry is not None else None
        if entries is None:
            raise RuntimeError("Nie udało się odczytać zawartości Google Drive.")
        files = plan_files(entries, root, args, folder)
    except Exception as exc:
        raise RuntimeError(
            "Nie można odczytać Google Drive. Sprawdź dostęp bez logowania, "
            "uprawnienia, limity, resourcekey i nazwy plików. "
            f"({type(exc).__name__})"
        ) from exc
    print(f"Google Drive: {len(files)} plików pasujących do filtrów.")
    for i, item in enumerate(files, 1):
        print(f"{i:4}. {item.relative.as_posix()}")
    if args.list:
        return
    if not files:
        raise RuntimeError("Brak plików pasujących do filtrów.")
    # Preflight: never overwrite existing files; reject collisions before transfers.
    for item in files:
        target = checked_target(root, item.relative)
        if target.exists() and not (args.skip_existing and target.is_file() and target.stat().st_size > 0):
            raise RuntimeError(f"Plik już istnieje lub jest pusty: {item.relative}. "
                               "Użyj --skip-existing dla niepustych plików albo zmień katalog.")
        if any(parent.exists() and not parent.is_dir()
               for parent in target.parents if parent.is_relative_to(root)):
            raise RuntimeError(f"Katalog docelowy jest plikiem: {item.relative}")
    failures = 0
    downloaded = 0
    skipped = 0
    for item in files:
        try:
            target = checked_target(root, item.relative)
            if args.skip_existing and target.is_file() and target.stat().st_size > 0:
                print(f"Pominięto: {item.relative}")
                skipped += 1
                continue
            if target.exists():
                raise RuntimeError("Plik docelowy już istnieje.")
            target.parent.mkdir(parents=True, exist_ok=True)
            source = {"url": item.url} if item.url else {"id": item.id}
            result = gdown.download(**source, output=str(target),
                                    resume=args.skip_existing, retries=2, **common)
            if not result or not target.is_file() or target.stat().st_size == 0:
                raise RuntimeError("Nie zapisano kompletnego, niepustego pliku.")
            downloaded += 1
        except Exception as exc:
            failures += 1
            print(f"Błąd: {item.relative} ({type(exc).__name__}). "
                  "Sprawdź dostęp, limity i miejsce na dysku.", file=sys.stderr)
    print(f"Pobrano: {downloaded}; pominięto: {skipped}; błędy: {failures}")
    if failures:
        raise RuntimeError("Nie wszystkie pliki zostały pobrane.")
