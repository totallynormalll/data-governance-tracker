"""Метрики токсичности данных и интегральный индекс (по подходу «Экологии данных»).

Каждый показатель лежит в диапазоне 0–100: чем выше значение, тем «токсичнее»
данные. Группы показателей: объём, избыточность, актуальность, качество и
ответственность (человеческий фактор). Интегральный индекс — взвешенная сумма.
"""
from collections import defaultdict
from datetime import date

from .models import DataAsset, DataIssue, ResponsibilityAssignment

# Веса групп (сумма = 1). Ответственность и качество важнее остальных,
# поскольку тема работы — управление ответственностью за данные.
WEIGHTS = {
    "volume": 0.15,
    "redundancy": 0.15,
    "actuality": 0.15,
    "quality": 0.25,
    "responsibility": 0.30,
}

GROUP_LABELS = {
    "volume": "Объём",
    "redundancy": "Избыточность",
    "actuality": "Актуальность",
    "quality": "Качество",
    "responsibility": "Ответственность",
}

STALE_DAYS = 365
QUALITY_PENALTY = {"В норме": 0.0, "Не оценено": 0.5, "Требует внимания": 0.5, "Критическое": 1.0}
# Ориентировочные удельные показатели хранения (допущения, задаются в конфигурации).
COST_RUB_PER_GB_MONTH = 2.5
ENERGY_KWH_PER_TB_YEAR = 10.0

LEVELS = [(25, "низкий"), (50, "умеренный"), (101, "высокий")]


def _pct(part: float, whole: float) -> float:
    return round(100.0 * part / whole, 1) if whole else 0.0


def level(value: float) -> str:
    return next(label for limit, label in LEVELS if value < limit)


def integral_index(scores: dict, weights: dict = None) -> float:
    weights = weights or WEIGHTS
    return round(sum(weights[k] * scores[k] for k in weights), 1)


def find_duplicates(assets):
    """Группы дубликатов: совпадение контрольной суммы, а при её отсутствии —
    названия и системы-источника."""
    groups = defaultdict(list)
    for a in assets:
        if a.checksum:
            key = ("sha256", a.checksum)
        else:
            key = ("name", a.name.strip().lower(), (a.source_system or "").lower())
        groups[key].append(a)
    return [g for g in groups.values() if len(g) > 1]


def find_dark_data(assets):
    """«Тёмные данные»: нет владельца и куратора, нет описания либо давно не использовались."""
    today = date.today()
    result = []
    for a in assets:
        unmanaged = not a.has_owner and not a.has_steward
        stale = a.last_used is None or (today - a.last_used).days > STALE_DAYS
        if unmanaged and (stale or not (a.description or "").strip()):
            result.append(a)
    return result


def compute(weights: dict = None) -> dict:
    """Рассчитывает показатели по всем наборам данных."""
    weights = weights or WEIGHTS
    today = date.today()
    assets = DataAsset.query.all()
    n = len(assets)
    total_mb = sum(a.size_mb for a in assets)

    # Объём: доля объёма, приходящаяся на наборы, которые не используются в работе.
    idle_mb = sum(a.size_mb for a in assets if a.lifecycle_status != "Активен")
    volume = _pct(idle_mb, total_mb)

    # Избыточность: доля объёма лишних копий.
    stored_mb = sum(a.size_mb * max(a.copies, 1) for a in assets)
    extra_mb = sum(a.size_mb * (max(a.copies, 1) - 1) for a in assets)
    redundancy = _pct(extra_mb, stored_mb)

    # Актуальность: доля наборов без обращений дольше года.
    stale = [a for a in assets if a.last_used is None or (today - a.last_used).days > STALE_DAYS]
    actuality = _pct(len(stale), n)

    # Качество: взвешенная доля наборов с проблемным статусом качества.
    quality = _pct(sum(QUALITY_PENALTY.get(a.quality_status, 0.5) for a in assets), n)

    # Ответственность: среднее из четырёх долей «человеческого фактора».
    no_owner = _pct(sum(1 for a in assets if not a.has_owner), n)
    no_steward = _pct(sum(1 for a in assets if not a.has_steward), n)
    open_issues = [i for i in DataIssue.query.all() if i.status != "closed"]
    overdue = _pct(sum(1 for i in open_issues if i.is_overdue), len(open_issues))
    drafts = ResponsibilityAssignment.query.filter_by(status="draft").count()
    all_assign = ResponsibilityAssignment.query.count()
    unconfirmed = _pct(drafts, all_assign)
    responsibility = round((no_owner + no_steward + overdue + unconfirmed) / 4, 1)

    scores = {
        "volume": volume,
        "redundancy": redundancy,
        "actuality": actuality,
        "quality": quality,
        "responsibility": responsibility,
    }
    index = integral_index(scores, weights)

    total_gb = total_mb / 1024
    stored_gb = stored_mb / 1024
    recommendations = build_recommendations(
        weights=weights,
        extra_mb=extra_mb,
        idle_mb=idle_mb,
        scores=scores,
        details={"no_owner": no_owner, "no_steward": no_steward,
                 "overdue_issues": overdue, "unconfirmed": unconfirmed},
        counts={
            "no_owner": sum(1 for a in assets if not a.has_owner),
            "no_steward": sum(1 for a in assets if not a.has_steward),
            "overdue": sum(1 for i in open_issues if i.is_overdue),
            "drafts": drafts,
            "copies": sum(1 for a in assets if a.copies > 1),
            "idle": sum(1 for a in assets if a.lifecycle_status != "Активен"),
        },
    )
    return {
        "scores": scores,
        "weights": weights,
        "index": index,
        "level": level(index),
        "details": {
            "no_owner": no_owner,
            "no_steward": no_steward,
            "overdue_issues": overdue,
            "unconfirmed": unconfirmed,
        },
        "recommendations": recommendations,
        "index_after": round(max(index - sum(r["delta"] for r in recommendations), 0.0), 1),
        "duplicates": find_duplicates(assets),
        "dark": find_dark_data(assets),
        "storage": {
            "assets": n,
            "total_gb": round(total_gb, 2),
            "stored_gb": round(stored_gb, 2),
            "cost_month": round(stored_gb * COST_RUB_PER_GB_MONTH, 2),
            "cost_waste_month": round((extra_mb + idle_mb) / 1024 * COST_RUB_PER_GB_MONTH, 2),
            "energy_year": round(stored_gb / 1024 * ENERGY_KWH_PER_TB_YEAR, 3),
            "energy_waste_year": round((extra_mb + idle_mb) / 1024 / 1024 * ENERGY_KWH_PER_TB_YEAR, 3),
        },
    }


def build_recommendations(weights, extra_mb, idle_mb, scores, details, counts) -> list:
    """Практические рекомендации и прогноз их эффекта.

    delta — на сколько пунктов снизится интегральный индекс, если выполнить
    рекомендацию полностью; freed_gb и saving — высвобождаемый объём и экономия.
    """
    items = []

    def add(text, group_delta, group, freed_mb=0.0, resp_part=None):
        delta = weights[group] * (resp_part / 4 if resp_part is not None else group_delta)
        items.append({
            "text": text,
            "delta": round(delta, 2),
            "freed_gb": round(freed_mb / 1024, 2),
            "saving": round(freed_mb / 1024 * COST_RUB_PER_GB_MONTH, 2),
        })

    if counts["copies"]:
        add(f"Удалить лишние копии у {counts['copies']} наборов данных",
            scores["redundancy"], "redundancy", extra_mb)
    if counts["idle"]:
        add(f"Перевести в архив {counts['idle']} наборов, не используемых в работе",
            scores["volume"], "volume", idle_mb)
    if counts["no_owner"]:
        add(f"Назначить Data Owner для {counts['no_owner']} наборов без владельца",
            0, "responsibility", resp_part=details["no_owner"])
    if counts["no_steward"]:
        add(f"Назначить Data Steward для {counts['no_steward']} наборов без куратора",
            0, "responsibility", resp_part=details["no_steward"])
    if counts["overdue"]:
        add(f"Закрыть или пересогласовать {counts['overdue']} просроченных проблем качества",
            0, "responsibility", resp_part=details["overdue_issues"])
    if counts["drafts"]:
        add(f"Подтвердить {counts['drafts']} назначений в статусе черновика",
            0, "responsibility", resp_part=details["unconfirmed"])
    return items
