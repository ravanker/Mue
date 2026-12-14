"""Application constants, design tokens and logging configuration."""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

import flet as ft

LEGEND = {
    "Study": "#9D76F7",
    "Work": "#7AA3FF",
    "Travel": "#F4B65F",
    "Health": "#4CC9A0",
    "Personal": "#D782D2",
    "Deadline": "#F07489",
    "Family": "#E5A9CC",
    "Sport": "#94CBB4",
}
HABIT_COLORS = [
    "#C4B5E9",
    "#AFCDEA",
    "#E9BEDA",
    "#E8D0A5",
    "#ADD8C6",
    "#E7B5C1",
    "#CCC1E8",
    "#B8D8DF",
]

WEEKDAY_SHORT_EN = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
WEEKDAY_SHORT_RU = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]

HOURS = [f"{h:02d}" for h in range(24)]
MINUTES = [f"{m:02d}" for m in range(0, 60, 5)]

REC_LABELS = {"daily": "↻ daily", "weekly": "↻ weekly", "monthly": "↻ monthly"}
REC_OPTIONS = ["None", "Daily", "Weekly", "Monthly"]
REC_TEXT = {
    "None": "Не повторять",
    "Daily": "Каждый день",
    "Weekly": "Каждую неделю",
    "Monthly": "Каждый месяц",
}
REC_MAP = {"None": None, "Daily": "daily", "Weekly": "weekly", "Monthly": "monthly"}
REC_REVERSE = {v: k for k, v in REC_MAP.items() if v}

# ── Design system: light / dark ─────────────────
LIGHT = {
    "bg": "#F3F1F9",
    "surface": "#FFFFFF",
    "surface_2": "#F2EFF8",
    "elevated": "#FFFFFF",
    "text": "#242034",
    "text_sec": "#655D78",
    "text_muted": "#716981",
    "accent_soft": "#EDE5FC",
    "border": "#DDD7E9",
    "danger": "#B63755",
    "danger_soft": "#FCE9EF",
    "success": "#197656",
    "warning": "#916000",
    "info": "#355EC6",
    "nav": "#FCFAFF",
    "shadow": "#352548",
    "accent": "#7441E8",
    "accent_hover": "#8654EE",
    "accent_pressed": "#6434CA",
    "accent_text": "#FFFFFF",
    "accent_2": "#7852B9",
    "glow": "#9254F4",
    "focus": "#7441E8",
}

DARK = {
    "bg": "#090A12",
    "surface": "#191A27",
    "surface_2": "#10111B",
    "elevated": "#222335",
    "text": "#F5F3FA",
    "text_sec": "#B6B3C7",
    "text_muted": "#A09CAF",
    "accent_soft": "#302344",
    "border": "#303144",
    "danger": "#F07489",
    "danger_soft": "#38212D",
    "success": "#4CC9A0",
    "warning": "#F4B65F",
    "info": "#7AA3FF",
    "nav": "#10111B",
    "shadow": "#000000",
    "accent": "#7441E8",
    "accent_hover": "#8654EE",
    "accent_pressed": "#6434CA",
    "accent_text": "#FFFFFF",
    "accent_2": "#C59AFF",
    "glow": "#9254F4",
    "focus": "#C59AFF",
}

# Multi-stop gradients for metric / highlight cards
GRAD_GREEN = ["#EECBA1", "#A4CD67", "#38A34B", "#216638"]
GRAD_WARM = ["#BBCFD4", "#EBC391", "#F4A126", "#EA846F", "#C2ADB9"]
GRAD_PINK = ["#F1D8D8", "#F4ADB8", "#ED628D"]

# Spacing scale (px)
SPACE = (0, 4, 8, 12, 16, 24, 32, 48, 64)

# Radii
RADIUS_CARD = 22
RADIUS_CARD_SM = 20
RADIUS_INPUT = 14
RADIUS_MODAL = 28
RADIUS_PILL = 999

# ── i18n ────────────────────────────────────────
I18N = {
    "en": {
        "app_sub": "Planner",
        "today": "Today",
        "calendar": "Calendar",
        "habits": "Habits",
        "notes": "Notes",
        "settings": "Settings",
        "schedule": "Schedule",
        "todo": "To-do",
        "statistics": "Statistics",
        "habits_title": "Habits",
        "filter": "Filter",
        "search_events": "Search events…",
        "search_notes": "Search",
        "add": "+ Add",
        "add_event": "Add event",
        "edit_event": "Edit event",
        "new_todo": "New to-do",
        "new_habit": "New habit",
        "save": "Save",
        "cancel": "Cancel",
        "delete": "Delete",
        "no_events": "No events today — enjoy the free time",
        "no_tasks": "No tasks",
        "no_habits": "No habits yet",
        "no_plans": "No plans for this day",
        "select_day": "Select a day",
        "tasks": "Tasks",
        "events_today": "Events today",
        "this_week": "This week",
        "mark_on_today": "Mark habits on the Today tab · monthly overview",
        "check_on_today": "Check off on the Today tab",
        "date": "Date (DD.MM.YYYY)",
        "time": "Time",
        "title": "Title",
        "category": "Category",
        "repeat": "Repeat",
        "repeat_until": "Repeat until (optional)",
        "required": "Date and title are required",
        "name": "Name",
        "color": "Color",
        "what_todo": "What needs to be done?",
        "new_note": "New note",
        "untitled": "Untitled",
        "cat_Family": "Family",
        "cat_Sport": "Sport",
        "cat_Study": "Study",
        "cat_Work": "Work",
        "cat_Travel": "Travel",
        "cat_Health": "Health",
        "cat_Personal": "Personal",
        "cat_Deadline": "Deadlines",
        "lang": "EN",
        "theme": "Theme",
        "theme_light": "Light",
        "theme_dark": "Dark",
        "theme_system": "System",
        "profile": "Profile",
        "notifications": "Notifications",
        "appearance": "Appearance",
        "language": "Language",
        "empty_title": "Nothing here yet",
        "empty_hint": "Add your first item to get started",
        "error_title": "Something went wrong",
        "loading": "Loading…",
    },
    "ru": {
        "app_sub": "Планировщик",
        "today": "Сегодня",
        "calendar": "Календарь",
        "habits": "Привычки",
        "notes": "Заметки",
        "settings": "Настройки",
        "schedule": "Расписание",
        "todo": "Дела",
        "statistics": "Статистика",
        "habits_title": "Привычки",
        "filter": "Фильтр",
        "search_events": "Поиск событий…",
        "search_notes": "Поиск",
        "add": "+ Добавить",
        "add_event": "Новое событие",
        "edit_event": "Изменить событие",
        "new_todo": "Новая задача",
        "new_habit": "Новая привычка",
        "save": "Сохранить",
        "cancel": "Отмена",
        "delete": "Удалить",
        "no_events": "Нет событий — свободный день",
        "no_tasks": "Нет задач",
        "no_habits": "Пока нет привычек",
        "no_plans": "Нет планов на этот день",
        "select_day": "Выберите день",
        "tasks": "Задачи",
        "events_today": "События сегодня",
        "this_week": "На этой неделе",
        "mark_on_today": "Отмечайте привычки на вкладке Сегодня · обзор за месяц",
        "check_on_today": "Отмечайте на вкладке Сегодня",
        "date": "Дата (ДД.ММ.ГГГГ)",
        "time": "Время",
        "title": "Название",
        "category": "Категория",
        "repeat": "Повтор",
        "repeat_until": "Повторять до (необяз.)",
        "required": "Нужны дата и название",
        "name": "Название",
        "color": "Цвет",
        "what_todo": "Что нужно сделать?",
        "new_note": "Новая заметка",
        "untitled": "Без названия",
        "cat_Family": "Семья",
        "cat_Sport": "Спорт",
        "cat_Study": "Учёба",
        "cat_Work": "Работа",
        "cat_Travel": "Поездки",
        "cat_Health": "Здоровье",
        "cat_Personal": "Личное",
        "cat_Deadline": "Сроки",
        "lang": "RU",
        "theme": "Тема",
        "theme_light": "Светлая",
        "theme_dark": "Тёмная",
        "theme_system": "Системная",
        "profile": "Профиль",
        "notifications": "Уведомления",
        "appearance": "Оформление",
        "language": "Язык",
        "empty_title": "Пока пусто",
        "empty_hint": "Добавьте первый элемент, чтобы начать",
        "error_title": "Что-то пошло не так",
        "loading": "Загрузка…",
    },
}

MONTHS_EN = [
    "",
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]
MONTHS_RU = [
    "",
    "Январь",
    "Февраль",
    "Март",
    "Апрель",
    "Май",
    "Июнь",
    "Июль",
    "Август",
    "Сентябрь",
    "Октябрь",
    "Ноябрь",
    "Декабрь",
]
WEEKDAYS_EN = [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
]
WEEKDAYS_RU = [
    "Понедельник",
    "Вторник",
    "Среда",
    "Четверг",
    "Пятница",
    "Суббота",
    "Воскресенье",
]


def fmt_date(d) -> str:
    """YYYY-MM-DD or date → DD.MM.YYYY."""
    if isinstance(d, str):
        if len(d) == 10 and d[4] == "-":
            y, m, day = d.split("-")
            return f"{day}.{m}.{y}"
        return d
    return d.strftime("%d.%m.%Y")


def parse_date(s: str) -> str | None:
    from datetime import datetime

    for pattern in ("%d.%m.%Y", "%d-%m-%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime((s or "").strip(), pattern).date().isoformat()
        except ValueError:
            pass
    return None


DARK.update(
    bg="#080912",
    surface="#151624",
    surface_2="#10111D",
    elevated="#222238",
    border="#3C355A",
    accent="#8747ED",
    accent_2="#D0ADFF",
    accent_soft="#33224F",
    text="#FAF7FF",
    text_sec="#C3BCD6",
    text_muted="#ABA2BF",
    nav="#141322",
)
LIGHT.update(
    bg="#E7F3FC",
    surface="#FCFEFF",
    surface_2="#F0F7FC",
    elevated="#FFFFFF",
    border="#D4E5F0",
    accent="#397DA1",
    accent_2="#376F8B",
    accent_soft="#DCEEF8",
    text="#263A4C",
    text_sec="#526B7C",
    text_muted="#627989",
    nav="#EAF5FD",
    focus="#367EA2",
)


def colors(dark):
    return DARK if dark else LIGHT


def glow_shadow(color, blur=20, opacity=0.24):
    return ft.BoxShadow(
        blur_radius=blur,
        spread_radius=0,
        offset=ft.Offset(0, 3),
        color=ft.Colors.with_opacity(opacity, color),
    )


def soft_shadow(dark, blur=24, y=8, opacity=0.08):
    return ft.BoxShadow(
        blur_radius=blur,
        offset=ft.Offset(0, y),
        color=ft.Colors.with_opacity(0.24 if dark else opacity, "#110624"),
    )


def menu_shadow(dark):
    return soft_shadow(dark, 32, 12, 0.14)


def modal_shadow(dark):
    return soft_shadow(dark, 48, 16, 0.22)


def accent_gradient(dark=True):
    return ft.LinearGradient(
        begin=ft.Alignment(-1, -1),
        end=ft.Alignment(1, 1),
        colors=["#6330C2", "#A139D0", "#AE308D"] if dark else ["#397DA1", "#4A7399", "#706F9E"],
    )


def soft_bg_gradient(dark):
    return ft.LinearGradient(
        begin=ft.Alignment(-1, -1),
        end=ft.Alignment(1, 1),
        colors=["#17102B", "#080912", "#10152A"] if dark else ["#DDEFFD", "#F1FAFF", "#EDE5FA"],
        stops=[0, 0.55, 1],
    )


def card_gradient(dark, tone="violet"):
    starts = {
        "violet": ("#32234C", "#F3F1FD"),
        "pink": ("#40203E", "#FCEFFC"),
        "blue": ("#1B304B", "#E9F7FF"),
        "teal": ("#193C40", "#ECFAFA"),
    }
    a = starts.get(tone, starts["violet"])[0 if dark else 1]
    return ft.LinearGradient(
        begin=ft.Alignment(-1, -1),
        end=ft.Alignment(1, 1),
        colors=[a, colors(dark)["surface"], colors(dark)["surface"]],
        stops=[0, 0.62, 1],
    )


def metric_gradient(kind="green", dark=False):
    return card_gradient(
        dark, {"green": "teal", "warm": "blue", "pink": "pink"}.get(kind, "violet")
    )


def scale(width, base):
    return base


def is_mobile(width):
    return (width or 1280) < 700


def is_tablet(width):
    return 700 <= (width or 1280) < 1000


def content_max_width(width):
    return None


LOG_DIR = Path(__file__).resolve().parents[1] / "logs"


def configure_logging():
    logger = logging.getLogger("day_planner")

    if logger.handlers:
        return

    logger.setLevel(logging.INFO)
    logger.propagate = False

    formatter = logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")

    console = logging.StreamHandler()
    console.setFormatter(formatter)

    logger.addHandler(console)

    try:
        LOG_DIR.mkdir(
            parents=True,
            exist_ok=True,
        )

        file_handler = RotatingFileHandler(
            LOG_DIR / "mue.log",
            maxBytes=2 * 1024 * 1024,
            backupCount=3,
            encoding="utf-8",
        )

        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    except OSError:
        logger.warning(
            "File logging is unavailable",
            exc_info=True,
        )
