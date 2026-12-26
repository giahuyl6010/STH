"""Read-only shortcut catalog for the application picker."""
from pathlib import Path


def build_catalog(folders, extra=()):
    paths = {}
    for folder in folders:
        try:
            for path in Path(folder).rglob('*.lnk'):
                if path.is_file():
                    paths[str(path).casefold()] = str(path)
        except OSError:
            continue
    for value in extra:
        if isinstance(value, str) and Path(value).is_file():
            paths[value.casefold()] = value
    return sorted(paths.values(), key=lambda p: (Path(p).stem.casefold(), p.casefold()))


def filter_catalog(paths, query):
    query = query.strip().casefold()
    return [path for path in paths if query in path.casefold()]
