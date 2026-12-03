"""ORM-модели системы разграничения ответственности Data Owner / Data Steward."""
from datetime import date, datetime

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from .constants import (
    ASSIGNMENT_STATUS_LABELS,
    ISSUE_STATUS_LABELS,
    ROLE_LABELS,
)
from .crypto import EncryptedText
from .extensions import db


class User(UserMixin, db.Model):
    """Учётная запись пользователя системы."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.Text, nullable=False)
    login = db.Column(db.Text, unique=True, nullable=False)
    password_hash = db.Column(db.Text, nullable=False)
    system_role = db.Column(db.Text, nullable=False, default="viewer")
    is_active = db.Column(db.Boolean, nullable=False, default=True)

    assignments = db.relationship(
        "ResponsibilityAssignment",
        foreign_keys="ResponsibilityAssignment.user_id",
        back_populates="user",
        lazy="selectin",
    )
    reported_issues = db.relationship(
        "DataIssue",
        foreign_keys="DataIssue.reported_by",
        back_populates="reporter",
        lazy="selectin",
    )

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    def has_role(self, *roles: str) -> bool:
        return self.system_role in roles

    @property
    def role_label(self) -> str:
        return ROLE_LABELS.get(self.system_role, self.system_role)

    def __repr__(self) -> str:  # pragma: no cover - отладочное представление
        return f"<User {self.login}>"


class Project(db.Model):
    """Проект организации, в рамках которого используются наборы данных."""

    __tablename__ = "projects"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.Text, nullable=False)
    description = db.Column(db.Text)
    manager_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    status = db.Column(db.Text, nullable=False, default="Активен")

    manager = db.relationship("User", foreign_keys=[manager_id])
    assets = db.relationship(
        "DataAsset",
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="DataAsset.name",
        lazy="selectin",
    )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Project {self.name}>"


class DataAsset(db.Model):
    """Набор данных, за который назначаются ответственные."""

    __tablename__ = "data_assets"

    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey("projects.id"), nullable=False)
    name = db.Column(db.Text, nullable=False)
    description = db.Column(EncryptedText)
    classification = db.Column(db.Text, nullable=False, default="Внутренние")
    source_system = db.Column(db.Text)
    quality_status = db.Column(db.Text, nullable=False, default="Не оценено")
    lifecycle_status = db.Column(db.Text, nullable=False, default="Активен")
    # Показатели хранения, используемые при расчёте токсичности данных.
    size_mb = db.Column(db.Float, nullable=False, default=0.0)
    last_used = db.Column(db.Date)
    copies = db.Column(db.Integer, nullable=False, default=1)
    # Инвентаризация источника: путь и контрольная сумма файла.
    file_path = db.Column(db.Text)
    checksum = db.Column(db.String(64))

    project = db.relationship("Project", back_populates="assets")
    assignments = db.relationship(
        "ResponsibilityAssignment",
        back_populates="data_asset",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    rules = db.relationship(
        "ResponsibilityRule",
        back_populates="data_asset",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    issues = db.relationship(
        "DataIssue",
        back_populates="data_asset",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    @property
    def active_assignments(self):
        """Назначения, действующие на текущую дату."""
        today = date.today()
        return [
            a
            for a in self.assignments
            if a.status == "active" and (a.end_date is None or a.end_date >= today)
        ]

    def users_with_role(self, role: str):
        return [
            a.user
            for a in self.active_assignments
            if a.responsibility_role == role and a.user is not None
        ]

    @property
    def owners(self):
        return self.users_with_role("owner")

    @property
    def stewards(self):
        return self.users_with_role("steward")

    @property
    def has_owner(self) -> bool:
        return bool(self.owners)

    @property
    def has_steward(self) -> bool:
        return bool(self.stewards)

    @property
    def open_issues(self):
        return [i for i in self.issues if i.status != "closed"]

    def __repr__(self) -> str:  # pragma: no cover
        return f"<DataAsset {self.name}>"


class ResponsibilityAssignment(db.Model):
    """Назначение сотрудника на роль Data Owner или Data Steward."""

    __tablename__ = "responsibility_assignments"

    id = db.Column(db.Integer, primary_key=True)
    data_asset_id = db.Column(
        db.Integer, db.ForeignKey("data_assets.id"), nullable=False
    )
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    responsibility_role = db.Column(db.Text, nullable=False)
    start_date = db.Column(db.Date, nullable=False, default=date.today)
    end_date = db.Column(db.Date)
    approved_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    status = db.Column(db.Text, nullable=False, default="draft")

    data_asset = db.relationship("DataAsset", back_populates="assignments")
    user = db.relationship(
        "User", foreign_keys=[user_id], back_populates="assignments"
    )
    approver = db.relationship("User", foreign_keys=[approved_by])

    @property
    def role_label(self) -> str:
        return ROLE_LABELS.get(self.responsibility_role, self.responsibility_role)

    @property
    def status_label(self) -> str:
        return ASSIGNMENT_STATUS_LABELS.get(self.status, self.status)

    @property
    def is_current(self) -> bool:
        today = date.today()
        return self.status == "active" and (
            self.end_date is None or self.end_date >= today
        )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Assignment {self.responsibility_role} {self.user_id}>"


class ResponsibilityRule(db.Model):
    """Обязанность или правило, закреплённое за ролью на наборе данных."""

    __tablename__ = "responsibility_rules"

    id = db.Column(db.Integer, primary_key=True)
    data_asset_id = db.Column(
        db.Integer, db.ForeignKey("data_assets.id"), nullable=False
    )
    responsibility_role = db.Column(db.Text, nullable=False)
    rule_name = db.Column(db.Text, nullable=False)
    description = db.Column(db.Text)
    frequency = db.Column(db.Text)
    is_mandatory = db.Column(db.Boolean, nullable=False, default=False)

    data_asset = db.relationship("DataAsset", back_populates="rules")

    @property
    def role_label(self) -> str:
        return ROLE_LABELS.get(self.responsibility_role, self.responsibility_role)

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Rule {self.rule_name}>"


class DataIssue(db.Model):
    """Проблема качества данных по набору."""

    __tablename__ = "data_issues"

    id = db.Column(db.Integer, primary_key=True)
    data_asset_id = db.Column(
        db.Integer, db.ForeignKey("data_assets.id"), nullable=False
    )
    title = db.Column(db.Text, nullable=False)
    description = db.Column(EncryptedText)
    severity = db.Column(db.Text, nullable=False, default="Средняя")
    status = db.Column(db.Text, nullable=False, default="new")
    reported_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    responsible_user_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)
    due_date = db.Column(db.Date)

    data_asset = db.relationship("DataAsset", back_populates="issues")
    reporter = db.relationship(
        "User", foreign_keys=[reported_by], back_populates="reported_issues"
    )
    responsible = db.relationship("User", foreign_keys=[responsible_user_id])

    @property
    def status_label(self) -> str:
        return ISSUE_STATUS_LABELS.get(self.status, self.status)

    @property
    def is_overdue(self) -> bool:
        return (
            self.due_date is not None
            and self.due_date < date.today()
            and self.status != "closed"
        )

    @property
    def days_left(self):
        if self.due_date is None:
            return None
        return (self.due_date - date.today()).days

    def __repr__(self) -> str:  # pragma: no cover
        return f"<DataIssue {self.title}>"


class AuditLog(db.Model):
    """Журнал ключевых действий пользователей."""

    __tablename__ = "audit_log"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    entity_type = db.Column(db.Text, nullable=False)
    entity_id = db.Column(db.Integer)
    action = db.Column(db.Text, nullable=False)
    changed_at = db.Column(db.DateTime, nullable=False, default=datetime.now)
    details = db.Column(db.Text)

    user = db.relationship("User", foreign_keys=[user_id])

    def __repr__(self) -> str:  # pragma: no cover
        return f"<AuditLog {self.action} {self.entity_type}>"


class MetricSnapshot(db.Model):
    """Сохранённый расчёт показателей токсичности и интегрального индекса."""

    __tablename__ = "metric_snapshots"

    id = db.Column(db.Integer, primary_key=True)
    calculated_at = db.Column(db.DateTime, nullable=False, default=datetime.now)
    calculated_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    volume = db.Column(db.Float, nullable=False)
    redundancy = db.Column(db.Float, nullable=False)
    actuality = db.Column(db.Float, nullable=False)
    quality = db.Column(db.Float, nullable=False)
    responsibility = db.Column(db.Float, nullable=False)
    integral_index = db.Column(db.Float, nullable=False)
    weights = db.Column(db.Text)  # JSON с весами на момент расчёта

    author = db.relationship("User", foreign_keys=[calculated_by])
