"""WTForms-формы приложения."""
from datetime import date

from flask_wtf import FlaskForm
from wtforms import (
    BooleanField,
    DateField,
    PasswordField,
    SelectField,
    StringField,
    SubmitField,
    TextAreaField,
)
from wtforms.validators import DataRequired, InputRequired, Length, Optional

from .constants import (
    ASSIGNMENT_ROLES,
    CLASSIFICATIONS,
    FREQUENCIES,
    ISSUE_STATUSES,
    LIFECYCLE_STATUSES,
    PROJECT_STATUSES,
    QUALITY_STATUSES,
    SEVERITIES,
    SYSTEM_ROLES,
)


def _choices(values):
    return [(value, value) for value in values]


class LoginForm(FlaskForm):
    login = StringField("Логин", validators=[DataRequired(), Length(max=100)])
    password = PasswordField("Пароль", validators=[DataRequired()])
    remember = BooleanField("Запомнить меня")
    submit = SubmitField("Войти")


class UserForm(FlaskForm):
    full_name = StringField("ФИО", validators=[DataRequired(), Length(max=150)])
    login = StringField("Логин", validators=[DataRequired(), Length(max=100)])
    system_role = SelectField(
        "Системная роль", choices=SYSTEM_ROLES, validators=[DataRequired()]
    )
    password = PasswordField(
        "Пароль", validators=[Optional(), Length(min=6, max=128)]
    )
    is_active = BooleanField("Учётная запись активна", default=True)
    submit = SubmitField("Сохранить")


class ProjectForm(FlaskForm):
    name = StringField("Название проекта", validators=[DataRequired(), Length(max=200)])
    description = TextAreaField("Описание и границы проекта")
    manager_id = SelectField(
        "Руководитель проекта", coerce=int, validators=[Optional()], default=0
    )
    status = SelectField(
        "Статус", choices=_choices(PROJECT_STATUSES), validators=[DataRequired()]
    )
    submit = SubmitField("Сохранить")


class AssetForm(FlaskForm):
    project_id = SelectField("Проект", coerce=int, validators=[InputRequired()])
    name = StringField("Название набора данных", validators=[DataRequired(), Length(max=200)])
    description = TextAreaField("Назначение и содержание данных")
    classification = SelectField(
        "Категория / критичность", choices=_choices(CLASSIFICATIONS), validators=[DataRequired()]
    )
    source_system = StringField("Система-источник", validators=[Optional(), Length(max=150)])
    quality_status = SelectField(
        "Статус качества", choices=_choices(QUALITY_STATUSES), validators=[DataRequired()]
    )
    lifecycle_status = SelectField(
        "Жизненный цикл", choices=_choices(LIFECYCLE_STATUSES), validators=[DataRequired()]
    )
    submit = SubmitField("Сохранить")


class AssignmentForm(FlaskForm):
    user_id = SelectField("Сотрудник", coerce=int, validators=[InputRequired()])
    responsibility_role = SelectField(
        "Роль", choices=ASSIGNMENT_ROLES, validators=[DataRequired()]
    )
    start_date = DateField("Дата начала", validators=[DataRequired()], default=date.today)
    end_date = DateField("Дата окончания", validators=[Optional()])
    submit = SubmitField("Назначить")


class RuleForm(FlaskForm):
    responsibility_role = SelectField(
        "Роль", choices=ASSIGNMENT_ROLES, validators=[DataRequired()]
    )
    rule_name = StringField("Название обязанности / правила", validators=[DataRequired(), Length(max=200)])
    description = TextAreaField("Что требуется выполнять")
    frequency = SelectField(
        "Периодичность контроля",
        choices=[("", "— не задана —")] + _choices(FREQUENCIES),
        validators=[Optional()],
    )
    is_mandatory = BooleanField("Обязательное правило в рамках проекта")
    submit = SubmitField("Сохранить")


class IssueForm(FlaskForm):
    title = StringField("Краткое описание проблемы", validators=[DataRequired(), Length(max=200)])
    description = TextAreaField("Подробности")
    severity = SelectField(
        "Серьёзность", choices=_choices(SEVERITIES), validators=[DataRequired()]
    )
    responsible_user_id = SelectField(
        "Ответственный за обработку", coerce=int, validators=[Optional()], default=0
    )
    due_date = DateField("Срок решения", validators=[Optional()])
    submit = SubmitField("Сохранить")


class IssueStatusForm(FlaskForm):
    status = SelectField("Статус", choices=ISSUE_STATUSES, validators=[DataRequired()])
    submit = SubmitField("Изменить статус")
