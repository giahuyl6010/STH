"""Local preferences and study history persistence."""
import json
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import NamedTemporaryFile


def read_data(path):
    try:
        data = json.loads(Path(path).read_text(encoding='utf-8'))
    except FileNotFoundError:
        return {}
    if not isinstance(data, dict):
        raise ValueError('Dữ liệu phải là một đối tượng JSON.')
    return data


def write_data(path, data):
    path = Path(path)
    temporary = None
    try:
        with NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as f:
            temporary = Path(f.name)
            json.dump(data, f, ensure_ascii=False, indent=2)
        temporary.replace(path)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def valid_history(items):
    if not isinstance(items, list):
        return []
    result = []
    for item in items:
        try:
            datetime.fromisoformat(item['date'])
            seconds = item['seconds']
            if type(seconds) is not int or not 0 <= seconds <= 86400:
                continue
            result.append(item)
        except (KeyError, TypeError, ValueError):
            continue
    return result


def totals(items, today):
    week = today - timedelta(days=today.weekday())
    day_seconds = week_seconds = 0
    for item in valid_history(items):
        date = datetime.fromisoformat(item['date']).date()
        if date == today:
            day_seconds += item['seconds']
        if week <= date <= today:
            week_seconds += item['seconds']
    return day_seconds, week_seconds
