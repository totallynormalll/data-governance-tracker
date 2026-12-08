"""Подключение источника данных (каталог файловой системы) и инвентаризация.

Для каждого файла собираются метаданные: имя, тип, объём, даты изменения и
последнего обращения, контрольная сумма SHA-256. Сканирование разрешено только
внутри корневого каталога SCAN_ROOT, чтобы пользователь не мог читать
произвольные файлы сервера.
"""
import hashlib
import os
from datetime import date, datetime

from .extensions import db
from .models import DataAsset

CHUNK = 1024 * 1024


class ScanError(Exception):
    """Ошибка сканирования с понятным пользователю сообщением."""


def sha256_of(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(CHUNK), b""):
            digest.update(chunk)
    return digest.hexdigest()


def resolve_directory(root: str, relative: str) -> str:
    root_real = os.path.realpath(root)
    target = os.path.realpath(os.path.join(root_real, relative or "."))
    if target != root_real and not target.startswith(root_real + os.sep):
        raise ScanError("Каталог находится за пределами разрешённой области сканирования.")
    if not os.path.isdir(target):
        raise ScanError("Каталог не найден или недоступен. Проверьте путь.")
    return target


def scan_directory(root: str, relative: str, project_id: int, max_files: int = 500) -> dict:
    """Регистрирует новые файлы каталога как наборы данных. Возвращает сводку."""
    target = resolve_directory(root, relative)
    added = skipped = errors = 0
    known = {a.file_path for a in DataAsset.query.filter(DataAsset.file_path.isnot(None))}
    for current, _dirs, files in os.walk(target):
        for filename in sorted(files):
            if added + skipped >= max_files:
                raise ScanError(f"Превышен лимит в {max_files} файлов за одно сканирование.")
            full = os.path.join(current, filename)
            if full in known:
                skipped += 1
                continue
            try:
                stat = os.stat(full)
                db.session.add(
                    DataAsset(
                        project_id=project_id,
                        name=filename,
                        description=f"Загружен при сканировании каталога {os.path.relpath(current, root) or '.'}",
                        source_system="Файловая система",
                        file_path=full,
                        checksum=sha256_of(full),
                        size_mb=round(stat.st_size / (1024 * 1024), 4),
                        last_used=date.fromtimestamp(stat.st_mtime),
                        lifecycle_status="Активен",
                    )
                )
                added += 1
            except OSError:
                errors += 1
    db.session.flush()
    return {"added": added, "skipped": skipped, "errors": errors,
            "scanned_at": datetime.now().isoformat(timespec="seconds")}
