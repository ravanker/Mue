"""Inline dashboard editing; persisted grid spans and drag order."""

import json
import math

import flet as ft

from .views.ui import icon_button, label

KEYS = [
    "schedule",
    "tasks",
    "focus",
    "habits",
    "upcoming",
    "weather",
    "currency",
    "free_time",
]
NAMES = [
    "Расписание",
    "Задачи",
    "Фокус",
    "Привычки",
    "Ближайшие события",
    "Погода",
    "Валюты",
    "Свободное время",
]
SETTING = "dashboard.layout.v2"


def layout(app, name=None):
    raw = app.db.get_setting(SETTING)
    if raw is None:
        raw = app.db.get_setting(
            "layout.v1." + app.db.get_setting("dashboard.active", "Личное"), "[]"
        )
    try:
        items = json.loads(raw)
    except (ValueError, TypeError):
        items = []
    if not isinstance(items, list):
        items = []
    result = []
    for x in items:
        if (
            not isinstance(x, dict)
            or x.get("id") not in KEYS
            or x["id"] in [v["id"] for v in result]
        ):
            continue
        result.append(
            {
                "id": x["id"],
                "visible": x.get("visible", True) is not False,
                "w": max(1, min(4, int(x.get("w", x.get("span", 1)))))
                if isinstance(x.get("w", x.get("span", 1)), (float, int))
                and math.isfinite(x.get("w", x.get("span", 1)))
                else 1,
                "h": 2 if x.get("h") == 2 else 1,
            }
        )
    result += [
        {"id": k, "visible": k != "free_time", "w": 1, "h": 1}
        for k in KEYS
        if k not in [x["id"] for x in result]
    ]
    return result


def save(app, items):
    app.db.set_setting(SETTING, json.dumps(items))


def arrange(items, cols, rows):
    """First-fit placement, no overlap, bounded pages (no document scrolling)."""
    pages = []
    for item in items:
        if not item.get("visible", True):
            continue
        w = min(cols, item.get("w", item.get("span", 1)))
        h = min(rows, item.get("h", 1))
        placed = False
        for page in pages:
            for y in range(rows - h + 1):
                for x in range(cols - w + 1):
                    cells = {
                        (xx, yy) for yy in range(y, y + h) for xx in range(x, x + w)
                    }
                    if not cells & page["used"]:
                        page["used"] |= cells
                        page["items"].append((item, x, y, w, h))
                        placed = True
                        break
                if placed:
                    break
            if placed:
                break
        if not placed:
            pages.append(
                {
                    "used": {(x, y) for y in range(h) for x in range(w)},
                    "items": [(item, 0, 0, w, h)],
                }
            )
    return pages or [{"used": set(), "items": []}]


def hide(app, key):
    items = layout(app)
    for item in items:
        if item["id"] == key:
            item["visible"] = False
    save(app, items)
    app._render_body()


def restore(app, key):
    items = layout(app)
    for item in items:
        if item["id"] == key:
            item["visible"] = True
    save(app, items)
    app.state.dashboard.page = 999
    app._render_body()


def restore_menu(app):
    hidden = [x for x in layout(app) if not x["visible"]]
    return ft.PopupMenuButton(
        icon=ft.Icons.ADD,
        tooltip="Вернуть виджет",
        icon_color=app.C()["accent_2"],
        items=[
            ft.PopupMenuItem(
                text=NAMES[KEYS.index(x["id"])],
                on_click=lambda e, k=x["id"]: restore(app, k),
            )
            for x in hidden
        ]
        or [ft.PopupMenuItem(text="Все виджеты уже добавлены", disabled=True)],
    )


def compose(app, factories, columns, width, height):
    rows = 1 if height < 420 else 2
    gap = 16
    pages = arrange(layout(app), columns, rows)
    app.state.dashboard.page = max(0, min(app.state.dashboard.page, len(pages) - 1))
    cw = (width - gap * (columns - 1)) / columns
    ch = (height - gap * (rows - 1)) / rows
    controls = []
    for item, x, y, w, h in pages[app.state.dashboard.page]["items"]:
        key = item["id"]
        ww = w * cw + (w - 1) * gap
        hh = h * ch + (h - 1) * gap
        card = factories[key]()
        box = ft.Container(left=x * (cw + gap), top=y * (ch + gap), width=ww, height=hh)
        layer = [ft.Container(content=card, left=0, right=0, top=0, bottom=0)]
        if app.state.dashboard.editing:

            def accept(e, key=key):
                source = app.page.get_control(e.src_id)
                if not source or source.data == key:
                    return
                items = layout(app)
                a = next(i for i, v in enumerate(items) if v["id"] == source.data)
                b = next(i for i, v in enumerate(items) if v["id"] == key)
                items.insert(b, items.pop(a))
                save(app, items)
                app._render_body()

            handle = ft.Container(
                padding=4,
                border_radius=8,
                bgcolor=app.C()["accent_soft"],
                content=ft.Icon(
                    ft.Icons.DRAG_INDICATOR, size=20, color=app.C()["accent_2"]
                ),
                tooltip="Переместить виджет",
            )
            drag = ft.Draggable(
                group="widgets",
                data=key,
                content=handle,
                content_feedback=ft.Container(
                    padding=18,
                    bgcolor=app.C()["surface"],
                    border_radius=14,
                    content=label(app, NAMES[KEYS.index(key)]),
                ),
            )
            layer.append(ft.Container(left=8, top=8, content=drag))
            layer.append(
                ft.Container(
                    right=6,
                    top=4,
                    content=icon_button(
                        app,
                        ft.Icons.CLOSE,
                        "Скрыть виджет",
                        lambda e, k=key: hide(app, k),
                    ),
                )
            )

            # Edge gestures only exist in edit mode. Preview stays inside the canvas.
            def resizer(axis, box=box, key=key, ww=ww, hh=hh, x=x, y=y):
                state = {"dx": 0, "dy": 0, "w": ww, "h": hh}

                def start(e):
                    state.update(dx=0, dy=0)

                def update(e):
                    state["dx"] += e.delta_x or 0
                    state["dy"] += e.delta_y or 0
                    if axis in ("x", "both"):
                        state["w"] = max(cw, min(width - box.left, ww + state["dx"]))
                        box.width = state["w"]
                    if axis in ("y", "both"):
                        state["h"] = max(ch, min(height - box.top, hh + state["dy"]))
                        box.height = state["h"]
                    box.update()

                def end(e):
                    items = layout(app)
                    for v in items:
                        if v["id"] == key:
                            v["w"] = max(
                                1, min(columns, round((state["w"] + gap) / (cw + gap)))
                            )
                            v["h"] = max(
                                1, min(rows, round((state["h"] + gap) / (ch + gap)))
                            )
                    save(app, items)
                    app._render_body()

                return ft.GestureDetector(
                    on_pan_start=start,
                    on_pan_update=update,
                    on_pan_end=end,
                    drag_interval=25,
                    mouse_cursor=ft.MouseCursor.RESIZE_LEFT_RIGHT
                    if axis == "x"
                    else ft.MouseCursor.RESIZE_UP_DOWN
                    if axis == "y"
                    else ft.MouseCursor.RESIZE_UP_LEFT_DOWN_RIGHT,
                    content=ft.Container(
                        bgcolor=ft.Colors.with_opacity(0.16, app.C()["accent"]),
                        border_radius=8,
                    ),
                )

            layer.extend(
                [
                    ft.Container(
                        right=0, top=52, bottom=20, width=10, content=resizer("x")
                    ),
                    ft.Container(
                        bottom=0, left=20, right=20, height=10, content=resizer("y")
                    ),
                    ft.Container(
                        right=0, bottom=0, width=24, height=24, content=resizer("both")
                    ),
                ]
            )
            box.content = ft.DragTarget(
                group="widgets", on_accept=accept, content=ft.Stack(layer)
            )
        else:
            box.content = ft.Stack(layer)
        controls.append(box)
    if not controls:
        controls = [
            ft.Container(
                left=0,
                right=0,
                top=20,
                content=label(
                    app, "Добавьте виджет через «+» в режиме редактирования.", 16
                ),
            )
        ]
    return ft.Stack(
        controls, width=width, height=height, clip_behavior=ft.ClipBehavior.HARD_EDGE
    ), len(pages)
