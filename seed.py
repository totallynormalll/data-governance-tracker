"""Заполнение базы демонстрационными данными.

Запуск:
    python seed.py           # дополнить пустую базу
    python seed.py --reset   # пересоздать базу и заполнить заново
"""
import argparse
from datetime import date, timedelta

from app import create_app
from app.audit import log_action
from app.extensions import db
from app.models import (
    DataAsset,
    DataIssue,
    Project,
    ResponsibilityAssignment,
    ResponsibilityRule,
    User,
)


def make_user(full_name, login, role, password):
    user = User(full_name=full_name, login=login, system_role=role, is_active=True)
    user.set_password(password)
    db.session.add(user)
    return user


def assign(asset, user, role, status, start, end=None, approved_by=None):
    assignment = ResponsibilityAssignment(
        data_asset_id=asset.id,
        user_id=user.id,
        responsibility_role=role,
        start_date=start,
        end_date=end,
        status=status,
        approved_by=approved_by.id if approved_by else None,
    )
    db.session.add(assignment)
    return assignment


def seed(reset=False):
    app = create_app()
    with app.app_context():
        if reset:
            db.drop_all()
        db.create_all()

        if User.query.count() and not reset:
            print("База уже содержит данные. Используйте --reset, чтобы пересоздать её.")
            return

        today = date.today()

        admin = make_user("Иванов Артём Петрович", "admin", "admin", "admin123")
        owner = make_user("Власова Анна Сергеевна", "owner", "owner", "owner123")
        owner2 = make_user("Громов Дмитрий Игоревич", "owner2", "owner", "owner123")
        steward = make_user("Кузнецов Сергей Михайлович", "steward", "steward", "steward123")
        steward2 = make_user("Лебедева Ольга Викторовна", "steward2", "steward", "steward123")
        viewer = make_user("Орлова Марина Андреевна", "viewer", "viewer", "viewer123")
        db.session.flush()

        sales = Project(
            name="Витрина продаж",
            description="Данные о заказах, товарах и остатках для управленческой отчётности.",
            manager_id=viewer.id,
            status="Активен",
        )
        clients = Project(
            name="Клиентская аналитика",
            description="Профили клиентов, история покупок и сегментация для маркетинга.",
            manager_id=viewer.id,
            status="Активен",
        )
        finance = Project(
            name="Финансовая отчётность",
            description="Бюджеты, план-факт и справочники для финансового блока.",
            manager_id=owner2.id,
            status="Активен",
        )
        db.session.add_all([sales, clients, finance])
        db.session.flush()

        assets = {}
        definitions = [
            ("sales_orders", sales, "Продажи по товарам", "Строки заказов, количество и сумма по каналам продаж.",
             "Внутренние", "ERP", "В норме", "Активен"),
            ("stock", sales, "Остатки на складах", "Текущие остатки по складам и резервам.",
             "Внутренние", "WMS", "Требует внимания", "Активен"),
            ("customers", clients, "Клиенты и сегменты", "Профили клиентов, контакты и маркетинговые сегменты.",
             "Персональные данные", "CRM", "Требует внимания", "Активен"),
            ("purchases", clients, "История покупок", "Обезличенная история транзакций для аналитики.",
             "Персональные данные", "DWH", "В норме", "Активен"),
            ("budget", finance, "Бюджет и план-факт", "Статьи бюджета, фактические расходы и отклонения.",
             "Конфиденциальные", "ERP", "Критическое", "Активен"),
            ("counterparties", finance, "Справочник контрагентов", "Реквизиты и договоры контрагентов.",
             "Внутренние", "MDM", "Не оценено", "Архивируется"),
            ("campaigns", sales, "Маркетинговые кампании", "Параметры и результаты рекламных кампаний.",
             "Внутренние", "Marketing", "В норме", "Выведен из использования"),
        ]
        for key, project, name, description, classification, source, quality, lifecycle in definitions:
            asset = DataAsset(
                project_id=project.id,
                name=name,
                description=description,
                classification=classification,
                source_system=source,
                quality_status=quality,
                lifecycle_status=lifecycle,
            )
            db.session.add(asset)
            assets[key] = asset
        db.session.flush()

        # Показатели хранения для расчёта токсичности (демонстрационные значения).
        storage = {
            "sales_orders": (5200, 3, 1), "stock": (1800, 10, 2), "customers": (950, 25, 1),
            "budget": (420, 5, 3), "counterparties": (310, 700, 2), "campaigns": (2600, 520, 4),
        }
        for key, (size_mb, days_ago, copies) in storage.items():
            if key in assets:
                assets[key].size_mb = size_mb
                assets[key].last_used = today - timedelta(days=days_ago)
                assets[key].copies = copies
        for key, asset in assets.items():
            if key not in storage:
                asset.size_mb = 600 + 150 * len(key)
                asset.last_used = today - timedelta(days=40 + 30 * len(key))
                asset.copies = 1 + len(key) % 3

        long_ago = today - timedelta(days=90)
        sales_owner = assign(assets["sales_orders"], owner, "owner", "active", long_ago, None, admin)
        sales_steward = assign(assets["sales_orders"], steward, "steward", "active", long_ago, None, owner)

        assign(assets["stock"], owner, "owner", "active", long_ago, None, admin)
        assign(assets["stock"], steward2, "steward", "active", long_ago, None, owner)

        assign(assets["customers"], owner2, "owner", "active", long_ago, None, admin)
        assign(assets["customers"], steward, "steward", "draft", today - timedelta(days=2), None, None)

        assign(assets["purchases"], owner2, "owner", "active", long_ago, None, admin)
        assign(assets["purchases"], steward, "steward", "active", long_ago, None, owner2)

        assign(assets["budget"], steward2, "steward", "active", long_ago, None, admin)

        assign(assets["campaigns"], owner, "owner", "active", long_ago, None, admin)
        assign(
            assets["campaigns"],
            steward,
            "steward",
            "finished",
            long_ago,
            today - timedelta(days=20),
            owner,
        )

        rules = [
            (assets["sales_orders"], "owner", "Согласование критичности и правил доступа",
             "Проверять актуальность категории данных и ограничений доступа.", "Ежеквартально", True),
            (assets["sales_orders"], "steward", "Контроль полноты заказов",
             "Сверять количество строк заказов с системой-источником.", "Еженедельно", True),
            (assets["sales_orders"], "steward", "Ведение описания полей",
             "Актуализировать описание полей и связей при изменении схемы.", "По событию", False),
            (assets["customers"], "owner", "Утверждение требований к качеству ПДн",
             "Согласовывать требования к полноте и актуальности персональных данных.", "Ежеквартально", True),
            (assets["customers"], "steward", "Контроль обезличивания",
             "Проверять, что в аналитические витрины не попадают лишние персональные данные.", "Ежедневно", True),
            (assets["budget"], "steward", "Сверка план-факт",
             "Сверять фактические расходы с бюджетом и объяснять отклонения.", "Ежемесячно", True),
        ]
        for asset, role, name, description, frequency, mandatory in rules:
            db.session.add(
                ResponsibilityRule(
                    data_asset_id=asset.id,
                    responsibility_role=role,
                    rule_name=name,
                    description=description,
                    frequency=frequency,
                    is_mandatory=mandatory,
                )
            )

        issues = [
            (assets["stock"], "Расхождение остатков между WMS и DWH",
             "В трёх складах остатки в витрине отличаются от WMS более чем на 5%.",
             "Высокая", "in_work", steward2, today - timedelta(days=3), today - timedelta(days=10)),
            (assets["sales_orders"], "Дубликаты заказов по каналу маркетплейса",
             "Заказы маркетплейса попадают в витрину дважды при повторной загрузке.",
             "Средняя", "new", steward, today + timedelta(days=5), today - timedelta(days=1)),
            (assets["customers"], "Не заполнен сегмент у 12% клиентов",
             "После миграции CRM у части клиентов отсутствует маркетинговый сегмент.",
             "Высокая", "in_work", steward, today + timedelta(days=2), today - timedelta(days=4)),
            (assets["budget"], "Ошибка валюты в статье бюджета",
             "Суммы по статье «ИТ-инфраструктура» загружены в рублях вместо тысяч рублей.",
             "Критическая", "waiting", steward2, today - timedelta(days=1), today - timedelta(days=7)),
            (assets["purchases"], "Устаревший справочник регионов",
             "В истории покупок используются коды регионов старого справочника.",
             "Низкая", "closed", steward, None, today - timedelta(days=30)),
            (assets["stock"], "Задержка загрузки остатков",
             "Ночная загрузка остатков завершается после 09:00, отчёт формируется по неполным данным.",
             "Средняя", "new", steward2, today + timedelta(days=7), today - timedelta(days=2)),
        ]
        for asset, title, description, severity, status, responsible, due, created in issues:
            issue = DataIssue(
                data_asset_id=asset.id,
                title=title,
                description=description,
                severity=severity,
                status=status,
                reported_by=steward.id,
                responsible_user_id=responsible.id,
                due_date=due,
                created_at=created,
            )
            db.session.add(issue)

        db.session.flush()

        # Несколько записей журнала для наглядности.
        log_action(admin, "projects", sales.id, "создание", "Создан проект «Витрина продаж»")
        log_action(admin, "data_assets", assets["sales_orders"].id, "создание",
                   "Создан набор данных «Продажи по товарам»")
        log_action(admin, "responsibility_assignments", sales_owner.id, "назначение",
                   "Власова Анна Сергеевна назначена на роль Data Owner")
        log_action(owner, "responsibility_assignments", sales_steward.id, "согласование",
                   "Подтверждено назначение Data Steward по набору «Продажи по товарам»")
        log_action(steward2, "data_issues", 1, "создание",
                   "Зарегистрирована проблема «Расхождение остатков между WMS и DWH»")
        log_action(steward, "data_issues", 5, "закрытие",
                   "Статус проблемы «Устаревший справочник регионов»: В работе → Закрыта")

        db.session.commit()

        print("Демонстрационные данные загружены.")
        print("Учётные записи:")
        print("  admin   / admin123   — администратор")
        print("  owner   / owner123   — Data Owner")
        print("  owner2  / owner123   — Data Owner")
        print("  steward / steward123 — Data Steward")
        print("  steward2/ steward123 — Data Steward")
        print("  viewer  / viewer123  — наблюдатель")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Заполнение базы демонстрационными данными")
    parser.add_argument("--reset", action="store_true", help="пересоздать базу данных")
    args = parser.parse_args()
    seed(reset=args.reset)
