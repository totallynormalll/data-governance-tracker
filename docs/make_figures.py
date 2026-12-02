"""Генерация рисунков для пояснительной записки."""
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Ellipse, FancyBboxPatch

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "figures")
os.makedirs(OUT, exist_ok=True)

plt.rcParams["font.family"] = "DejaVu Sans"
plt.rcParams["font.size"] = 11

NAVY = "#17233f"
BLUE = "#2f6fed"
TEAL = "#0f9d8a"
GREY = "#6b7285"
LIGHT = "#eef2fa"


def rounded_box(ax, x, y, w, h, text, fc=LIGHT, ec=BLUE, fs=11, bold=False, tc=NAVY):
    patch = FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.02,rounding_size=0.12",
        linewidth=1.4, edgecolor=ec, facecolor=fc, zorder=2,
    )
    ax.add_patch(patch)
    ax.text(
        x + w / 2, y + h / 2, text,
        ha="center", va="center", fontsize=fs,
        color=tc, fontweight="bold" if bold else "normal", zorder=3,
        linespacing=1.35,
    )


def arrow(ax, x1, y1, x2, y2, label=None, color=GREY, ls="-"):
    ax.annotate(
        "", xy=(x2, y2), xytext=(x1, y1),
        arrowprops=dict(arrowstyle="-|>", color=color, lw=1.2, linestyle=ls,
                        shrinkA=2, shrinkB=2),
        zorder=1,
    )
    if label:
        ax.text((x1 + x2) / 2, (y1 + y2) / 2 + 0.12, label,
                ha="center", va="bottom", fontsize=9, color=color)


def figure_architecture():
    fig, ax = plt.subplots(figsize=(10, 5.4))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 5.6)
    ax.axis("off")

    rounded_box(ax, 3.4, 4.7, 3.2, 0.65, "Пользователь (браузер)", fc="#ffffff", ec=NAVY, bold=True)
    rounded_box(ax, 0.6, 3.45, 8.8, 0.85,
                "Уровень представления\nJinja2 · Bootstrap 5 · Chart.js", fc="#f7f9ff", ec=BLUE)
    rounded_box(ax, 0.6, 2.15, 8.8, 0.85,
                "Уровень приложения\nFlask · blueprints · Flask-Login · Flask-WTF", fc="#f2fbf8", ec=TEAL)
    rounded_box(ax, 0.6, 0.85, 8.8, 0.85,
                "Уровень доступа к данным\nSQLAlchemy ORM · модели предметной области", fc="#fff8ec", ec="#c98a12")

    # цилиндр БД
    ax.add_patch(plt.Rectangle((3.7, 0.05), 2.6, 0.55, facecolor="#e9edf5", edgecolor=NAVY, lw=1.4, zorder=2))
    ax.add_patch(Ellipse((5.0, 0.60), 2.6, 0.28, facecolor="#e9edf5", edgecolor=NAVY, lw=1.4, zorder=3))
    ax.text(5.0, 0.32, "SQLite / PostgreSQL", ha="center", va="center", fontsize=10, color=NAVY, zorder=4)

    for x in (2.2, 7.8):
        arrow(ax, x, 4.66, x, 4.33)
        arrow(ax, x, 3.43, x, 3.02)
        arrow(ax, x, 2.12, x, 1.72)
        arrow(ax, x, 0.82, x, 0.62)
    ax.text(8.05, 4.5, "HTTP-запросы\nHTML-страницы", fontsize=8.5, color=GREY, ha="left")
    ax.text(8.05, 3.2, "вызовы\nview-функций", fontsize=8.5, color=GREY, ha="left")
    ax.text(8.05, 1.9, "ORM-запросы", fontsize=8.5, color=GREY, ha="left")

    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "fig_architecture.png"), dpi=200, bbox_inches="tight")
    plt.close(fig)


def entity_box(ax, x, y, w, h, title, fields, ec=BLUE):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                linewidth=1.2, edgecolor=ec, facecolor="#ffffff", zorder=2))
    ax.add_patch(FancyBboxPatch((x, y + h - 0.38), w, 0.38,
                                boxstyle="round,pad=0.02,rounding_size=0.08",
                                linewidth=0, facecolor=ec, zorder=3, alpha=0.92))
    ax.text(x + 0.12, y + h - 0.19, title, ha="left", va="center", fontsize=9.5,
            color="#ffffff", fontweight="bold", zorder=4)
    for i, field in enumerate(fields):
        ax.text(x + 0.12, y + h - 0.55 - i * 0.21, field, ha="left", va="center",
                fontsize=7.8, color=NAVY, zorder=4, family="DejaVu Sans")


def polyline_arrow(ax, points, color=GREY):
    for (x1, y1), (x2, y2) in zip(points[:-2], points[1:-1]):
        ax.plot([x1, x2], [y1, y2], color=color, lw=1.0, linestyle="--", zorder=1)
    ax.annotate("", xy=points[-1], xytext=points[-2],
                arrowprops=dict(arrowstyle="-|>", color=color, lw=1.0, linestyle="--"),
                zorder=1)


def figure_er():
    fig, ax = plt.subplots(figsize=(12, 8))
    ax.set_xlim(0, 12.2)
    ax.set_ylim(0, 8.2)
    ax.axis("off")

    entity_box(ax, 0.2, 6.3, 2.6, 1.45, "users",
               ["id (PK)", "login (UNIQUE)", "full_name", "system_role", "is_active"], ec=NAVY)
    entity_box(ax, 4.6, 6.3, 2.9, 1.45, "projects",
               ["id (PK)", "name", "manager_id (FK)", "status"], ec=NAVY)

    entity_box(ax, 4.4, 3.9, 3.3, 1.75, "data_assets",
               ["id (PK)", "project_id (FK)", "name", "classification",
                "quality_status", "lifecycle_status"], ec=BLUE)

    entity_box(ax, 0.2, 1.75, 3.1, 1.85, "responsibility_assignments",
               ["id (PK)", "data_asset_id (FK)", "user_id (FK)",
                "responsibility_role", "approved_by (FK)", "status"], ec=TEAL)
    entity_box(ax, 4.4, 1.7, 3.2, 1.6, "responsibility_rules",
               ["id (PK)", "data_asset_id (FK)", "responsibility_role",
                "rule_name", "is_mandatory"], ec=TEAL)
    entity_box(ax, 8.4, 2.3, 3.2, 2.05, "data_issues",
               ["id (PK)", "data_asset_id (FK)", "title", "severity",
                "status", "reported_by (FK)", "responsible_user_id (FK)"], ec="#c98a12")
    entity_box(ax, 8.4, 5.6, 3.2, 1.75, "audit_log",
               ["id (PK)", "user_id (FK)", "entity_type", "entity_id",
                "action", "changed_at"], ec=GREY)

    # users -> projects
    arrow(ax, 2.8, 7.0, 4.6, 7.0, color=NAVY)
    ax.text(3.7, 7.12, "1 : N", fontsize=8.5, color=NAVY, ha="center")
    # projects -> data_assets
    arrow(ax, 6.05, 6.28, 6.05, 5.67, color=NAVY)
    ax.text(6.18, 5.95, "1 : N", fontsize=8.5, color=NAVY)
    # data_assets -> assignments
    arrow(ax, 4.4, 4.3, 3.3, 3.62, color=BLUE)
    ax.text(3.6, 4.2, "1 : N", fontsize=8.5, color=BLUE)
    # users -> assignments
    arrow(ax, 1.75, 6.28, 1.75, 3.62, color=NAVY)
    ax.text(1.87, 4.95, "1 : N\n(user_id,\napproved_by)", fontsize=8, color=NAVY, va="center")
    # data_assets -> rules
    arrow(ax, 5.6, 3.88, 5.6, 3.32, color=BLUE)
    ax.text(5.72, 3.6, "1 : N", fontsize=8.5, color=BLUE)
    # data_assets -> issues
    arrow(ax, 7.7, 4.45, 8.4, 3.75, color=BLUE)
    ax.text(7.95, 4.55, "1 : N", fontsize=8.5, color=BLUE)

    # users -> data_issues: обходной путь снизу
    polyline_arrow(ax, [(1.4, 6.28), (1.4, 0.9), (10.0, 0.9), (10.0, 2.28)], color=GREY)
    ax.text(5.8, 0.68, "1 : N (reported_by, responsible_user_id)", fontsize=8, color=GREY, ha="center")

    # users -> audit_log: обходной путь сверху
    polyline_arrow(ax, [(1.4, 7.77), (1.4, 8.05), (10.0, 8.05), (10.0, 7.37)], color=GREY)
    ax.text(5.8, 7.9, "1 : N (user_id)", fontsize=8, color=GREY, ha="center")

    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "fig_er.png"), dpi=200, bbox_inches="tight")
    plt.close(fig)


def figure_lifecycles():
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 5.6))
    for ax in (ax1, ax2):
        ax.set_xlim(0, 10)
        ax.set_ylim(0, 2.2)
        ax.axis("off")

    ax1.text(0.2, 1.95, "а) Жизненный цикл назначения ответственного", fontsize=11, color=NAVY, fontweight="bold")
    states = [(0.3, "Черновик\n(draft)"), (3.9, "Действует\n(active)"), (7.5, "Завершено\n(finished)")]
    for x, label in states:
        rounded_box(ax1, x, 0.45, 2.2, 0.85, label, fs=10)
    arrow(ax1, 2.5, 0.87, 3.9, 0.87)
    ax1.text(3.2, 1.0, "Подтверждение\nвладельцем", fontsize=8.5, color=GREY, ha="center")
    arrow(ax1, 6.1, 0.87, 7.5, 0.87)
    ax1.text(6.8, 1.0, "Завершение", fontsize=8.5, color=GREY, ha="center")

    ax2.text(0.2, 1.95, "б) Жизненный цикл проблемы качества", fontsize=11, color=NAVY, fontweight="bold")
    states2 = [(0.3, "Новая\n(new)"), (2.8, "В работе\n(in_work)"), (5.3, "Ожидает\nрешения"), (7.8, "Закрыта\n(closed)")]
    for x, label in states2:
        rounded_box(ax2, x, 0.45, 2.0, 0.85, label, fs=10, ec=TEAL)
    arrow(ax2, 2.3, 0.87, 2.8, 0.87)
    arrow(ax2, 4.8, 0.87, 5.3, 0.87)
    arrow(ax2, 7.3, 0.87, 7.8, 0.87)
    ax2.annotate("", xy=(4.0, 1.42), xytext=(6.0, 1.42),
                 arrowprops=dict(arrowstyle="-|>", color=GREY, lw=1.1, linestyle="--",
                                connectionstyle="arc3,rad=-0.25"))
    ax2.text(5.0, 1.62, "возврат в работу", fontsize=8.5, color=GREY, ha="center")

    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "fig_lifecycles.png"), dpi=200, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    figure_architecture()
    figure_er()
    figure_lifecycles()
    print("Рисунки сохранены в", OUT)
