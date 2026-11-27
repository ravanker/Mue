"""Today tab: schedule, todos, habits summary, event dialogs."""
from __future__ import annotations

from datetime import date, timedelta
from typing import TYPE_CHECKING

import flet as ft

from ..constants import LEGEND, HOURS, MINUTES, REC_OPTIONS, REC_MAP, REC_REVERSE, REC_TEXT, fmt_date, parse_date
from ..theme import colors, soft_shadow, glow_shadow, card_gradient
from .components import event_tile, tag_chip

if TYPE_CHECKING:
    from ..app import DayApp


def build_today(app: "DayApp") -> ft.Control:
    from datetime import datetime
    C = app.C()
    today = date.today()
    ds = today.isoformat()
    done, total = app.db.todo_stats()
    habits = app.db.get_habits()
    hd = sum(app.db.is_habit_done(h['id'], ds) for h in habits)
    events = app.db.get_events_for_date(ds, app.active_tags, app.event_query)
    def text(value, size=14, secondary=False):
        return ft.Text(value,size=size,color=C['text_sec'] if secondary else C['text'])
    def card(title, children, action=None, highlight=False):
        return ft.Container(padding=22,border_radius=22,border=ft.border.all(1,C['border']),
            gradient=card_gradient(app.dark),shadow=soft_shadow(app.dark),
            content=ft.Column([ft.Row([text(title,16),ft.Container(expand=True),*([action] if action else [])]),
                                  ft.Container(height=4),*children],spacing=12))
    def metric(title,value,subtitle,icon):
        return ft.Container(col={'xs':12,'sm':4},padding=20,border_radius=20,bgcolor=C['surface'],
            border=ft.border.all(1,C['border']),content=ft.Column([
                ft.Row([ft.Icon(icon,size=20,color=C['accent_2']),text(title,13,True)]),
                ft.Text(value,size=32,weight=ft.FontWeight.BOLD,color=C['text']),text(subtitle,12,True)],spacing=10))
    todo_rows=[]
    for td in app.db.get_todos():
        todo_rows.append(ft.Row([
            ft.Checkbox(value=bool(td['done']),fill_color=C['accent'],
                on_change=lambda e,i=td['id']:_toggle_todo(app,i,bool(e.control.value))),
            ft.Text(td['text'],expand=True,size=14,color=C['text_sec'] if td['done'] else C['text']),
            ft.IconButton(icon=ft.Icons.CLOSE,tooltip='Удалить задачу',icon_size=16,
                icon_color=C['text_sec'],on_click=lambda e,i=td['id']:_del_todo(app,i))],spacing=4))
    todo_filter=getattr(app,'todo_filter','all')
    rows=app.db.get_todos()
    todo_rows=[r for r,td in zip(todo_rows,rows) if todo_filter=='all' or bool(td['done'])==(todo_filter=='done')]
    def set_filter(value):
        app.todo_filter=value
        app._render_body()
    segments=ft.Row([ft.TextButton(label,on_click=lambda e,v=value:set_filter(v),
        style=ft.ButtonStyle(color=C['accent_2'] if value==todo_filter else C['text_sec']))
        for value,label in [('all','Все'),('open','В работе'),('done','Готово')]],wrap=True)
    task_card=card('Мои задачи',[segments,*todo_rows] if todo_rows else [segments,text('Список пуст — добавьте задачу',14,True)],
        ft.IconButton(icon=ft.Icons.ADD,tooltip='Добавить задачу',icon_color=C['accent_2'],on_click=lambda e:_add_todo_dialog(app)))
    schedule=card('Расписание на сегодня',[
        ft.Row([tag_chip(t,t in app.active_tags,app.dark,lambda e,t=t:_toggle_tag(app,t),label=app.t(f'cat_{t}')) for t in LEGEND],wrap=True,spacing=6),
        *[event_tile(r,app.dark,lambda r:_edit_event(app,r),lambda r:_delete_event(app,r)) for r in events],
        *([] if events else [text('Событий не найдено. Измените фильтр или добавьте план.',14,True)])],
        ft.IconButton(icon=ft.Icons.ADD,tooltip='Добавить событие',icon_color=C['accent_2'],on_click=lambda e:open_event_dialog(app,None,ds)))
    habit_rows=[]
    for h in habits:
        checked=app.db.is_habit_done(h['id'],ds)
        habit_rows.append(ft.Row([
            ft.Checkbox(value=checked,fill_color=C['accent'],on_change=lambda e,i=h['id']:_toggle_habit(app,i)),
            text(h['title']),ft.Container(expand=True),
            text(f"{app.db.get_habit_streak(h['id'])} дн.",12,True)],spacing=4))
    habits_card=card('Привычки сегодня',[
        ft.ProgressBar(value=hd/len(habits) if habits else 0,color=C['accent'],bgcolor=C['border'],border_radius=6),
        *habit_rows] if habits else [text('Добавьте привычку в разделе «Привычки»',14,True)])
    # Seven-day activity uses recorded history, not decorative percentages.
    start=today-timedelta(days=6)
    logs=app.db.get_habit_logs_for_range(start.isoformat(),ds)
    bars=[]
    for i in range(7):
        d=start+timedelta(days=i)
        count=sum((h['id'],d.isoformat()) in logs for h in habits)
        bars.append(ft.Column([text(str(count),12,True),
            ft.Container(width=22,height=8+count*14,border_radius=6,
                         bgcolor=C['accent'] if i==6 else C['accent_soft']),
            text(app._weekday_names()[d.weekday()],12,True)],alignment=ft.MainAxisAlignment.END,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,spacing=8))
    activity=card('Ритм недели',[text('Выполненные привычки за последние 7 дней',12,True),
        ft.Row(bars,height=146,alignment=ft.MainAxisAlignment.SPACE_BETWEEN,vertical_alignment=ft.CrossAxisAlignment.END)])
    upcoming=app.db.get_events_in_range((today+timedelta(days=1)).isoformat(),(today+timedelta(days=14)).isoformat())
    upcoming=sorted(upcoming,key=lambda x:(x['occ_date'],x['time']))[:4]
    future=card('Ближайшие планы',[
        ft.Container(padding=12,bgcolor=C['surface_2'],border_radius=12,content=ft.Column([
            text(r['title']),text(f"{fmt_date(r['occ_date'])} · {r['time']} · {app.t('cat_'+r['tag'])}",12,True)])) for r in upcoming
    ] or [text('Ближайшие дни свободны',14,True)],ft.TextButton('Календарь',on_click=lambda e:app._switch(1)))
    notes=app.db.get_notes()[:3]
    def open_note(nid):
        app.current_note_id=nid
        app._switch(3)
    notes_card=card('Быстрые заметки',[
        ft.Container(padding=12,bgcolor=C['surface_2'],border_radius=12,on_click=lambda e,i=n['id']:open_note(i),
            content=ft.Column([text(n['title']),ft.Text((n['content'] or '').replace('\n',' ')[:90],
                max_lines=2,overflow=ft.TextOverflow.ELLIPSIS,color=C['text_sec'],size=12)])) for n in notes
    ] or [text('Сохраните первую идею в заметках',14,True)],ft.TextButton('Все',on_click=lambda e:app._switch(3)))
    hour=datetime.now().hour
    greeting='Доброе утро' if 5<=hour<12 else 'Добрый день' if 12<=hour<18 else 'Добрый вечер' if 18<=hour<23 else 'Спокойной ночи'
    header=ft.Column([ft.Text(f'{greeting}. Ваш день — в одном месте.',size=28 if not app.is_mobile() else 24,
        weight=ft.FontWeight.BOLD,color=C['text']),text(f'{app._weekday_full(today)} · {fmt_date(today)}',14,True)],spacing=8)
    grid=ft.ResponsiveRow([
        ft.Column([schedule,task_card],col={'xs':12,'md':7,'lg':8},spacing=20),
        ft.Column([habits_card,activity,future,notes_card],col={'xs':12,'md':5,'lg':4},spacing=20),
    ],spacing=20,run_spacing=20)
    return ft.Column([header,ft.ResponsiveRow([
        metric('Задачи',f'{done} / {total}','Выполнено из общего списка',ft.Icons.CHECK_CIRCLE_OUTLINE),
        metric('Планы сегодня',str(len(events)),'С учётом выбранных фильтров',ft.Icons.CALENDAR_MONTH_OUTLINED),
        metric('Привычки',f'{hd} / {len(habits)}','Маленькие шаги каждый день',ft.Icons.AUTO_GRAPH),
    ],spacing=16,run_spacing=16),grid],spacing=24,scroll=ft.ScrollMode.AUTO,expand=True)


# ── helpers & handlers ──────────────────────────

def _stat_chip(app: "DayApp", text: str, color: str) -> ft.Container:
    C = app.C()
    return ft.Container(
        content=ft.Row([
            ft.Container(width=8, height=8, border_radius=4, bgcolor=color,
                         shadow=glow_shadow(color, 8, 0.5)),
            ft.Text(text, size=app.fs(11), color=C["text"]),
        ], spacing=6, tight=True),
        padding=ft.padding.symmetric(horizontal=10, vertical=6),
        border_radius=12, bgcolor=C["surface_2"],
        border=ft.border.all(1, C["border"]),
    )


def _toggle_tag(app: "DayApp", tag: str):
    app.active_tags.discard(tag) if tag in app.active_tags else app.active_tags.add(tag)
    app._render_body()


def _toggle_todo(app: "DayApp", tid: int, done: bool):
    app.db.toggle_todo(tid, done)
    app._render_body()


def _del_todo(app: "DayApp", tid: int):
    app.confirm_delete("Удалить задачу?", lambda: app.db.delete_todo(tid))


def _toggle_habit(app: "DayApp", hid: int):
    app.db.toggle_habit(hid, date.today().strftime("%Y-%m-%d"))
    app._render_body()


def _add_todo_dialog(app: "DayApp", e=None):
    C = app.C()
    field = ft.TextField(
        hint_text=app.t("what_todo"), autofocus=True, border_radius=12,
        border_color=C["border"], focused_border_color=C["accent"], color=C["text"],
    )

    def save(ev=None):
        text = (field.value or "").strip()
        if text:
            app.db.add_todo(text)
        app._close_dialog(dialog)
        app._render_body()

    dialog = ft.AlertDialog(
        modal=True, title=ft.Text(app.t("new_todo")), content=field,
        actions=[
            ft.TextButton(app.t("cancel"), on_click=lambda e: app._close_dialog(dialog)),
            ft.ElevatedButton(app.t("add"), bgcolor=C["accent"], color=C["accent_text"], on_click=save),
        ],
        actions_alignment=ft.MainAxisAlignment.END,
        bgcolor=C["surface"], shape=ft.RoundedRectangleBorder(radius=20),
    )
    app.page.overlay.append(dialog)
    dialog.open = True
    app.page.update()


def _edit_event(app: "DayApp", row):
    open_event_dialog(app, row, row["date"])


def _delete_event(app: "DayApp", row):
    app.confirm_delete("Удалить событие?", lambda: app.db.delete_event(row["id"]))


def open_event_dialog(app: "DayApp", event_row, date_str: str):
    """Shared event create/edit dialog (also used from calendar view)."""
    C = app.C()
    is_edit = event_row is not None
    # Local non-optional copy for type narrowing when editing
    existing = event_row if is_edit else None

    display_date = fmt_date(existing["date"] if existing is not None else date_str)
    date_f = ft.TextField(
        label=app.t("date"), value=display_date, border_radius=12,
        border_color=C["border"], focused_border_color=C["accent"], color=C["text"],
    )
    if existing is not None:
        hh = existing["time"][:2]
        mm = existing["time"][3:5]
        title_val = existing["title"]
        tag_val0 = existing["tag"]
        rec_val = REC_REVERSE.get(existing["recurrence"] or "", "None")
        rec_end_val = fmt_date(existing["recurrence_end"]) if existing["recurrence_end"] else ""
        edit_id = existing["id"]
    else:
        hh, mm = "09", "00"
        title_val, tag_val0, rec_val, rec_end_val = "", "Work", "None", ""
        edit_id = None
    try:
        mm = f"{(int(mm) // 5) * 5:02d}"
    except ValueError:
        mm = "00"
    hour_dd = ft.Dropdown(
        label="HH", value=hh if hh in HOURS else "09",
        options=[ft.dropdown.Option(h) for h in HOURS], width=100, border_radius=12,
    )
    min_dd = ft.Dropdown(
        label="MM", value=mm if mm in MINUTES else "00",
        options=[ft.dropdown.Option(m) for m in MINUTES], width=100, border_radius=12,
    )
    title_f = ft.TextField(
        label=app.t("title"), value=title_val,
        border_radius=12, border_color=C["border"],
        focused_border_color=C["accent"], color=C["text"],
    )
    tag_dd = ft.Dropdown(
        label=app.t("category"), value=tag_val0,
        options=[ft.dropdown.Option(key=tg, text=app.t(f"cat_{tg}")) for tg in LEGEND], border_radius=12,
    )
    rec_dd = ft.Dropdown(
        label=app.t("repeat"),
        value=rec_val,
        options=[ft.dropdown.Option(key=r, text=REC_TEXT[r]) for r in REC_OPTIONS], border_radius=12,
    )
    rec_end_f = ft.TextField(
        label=app.t("repeat_until"), value=rec_end_val, border_radius=12,
        border_color=C["border"], focused_border_color=C["accent"], color=C["text"],
    )
    err = ft.Text("", color=C["danger"], size=12)

    def save(e=None):
        d = parse_date(date_f.value or "")
        title = (title_f.value or "").strip()
        if not d or not title:
            err.value = app.t("required")
            app.page.update()
            return
        time_str = f"{hour_dd.value or '09'}:{min_dd.value or '00'}"
        rec = REC_MAP.get(rec_dd.value or "None")
        rec_end = parse_date(rec_end_f.value or "") if (rec_end_f.value or "").strip() else None
        if (rec_end_f.value or "").strip() and (not rec_end or rec_end < d):
            err.value = "Дата окончания повтора должна быть корректной и не раньше начала"
            app.page.update()
            return
        tag_val = tag_dd.value or "Work"
        if edit_id is not None:
            app.db.update_event(edit_id, d, time_str, title, tag_val, rec, rec_end)
        else:
            app.db.add_event(d, time_str, title, tag_val, rec, rec_end)
        app._close_dialog(dialog)
        app._render_body()

    dialog = ft.AlertDialog(
        modal=True,
        title=ft.Text(app.t("edit_event") if is_edit else app.t("add_event")),
        content=ft.Container(
            content=ft.Column(
                [date_f, ft.Row([hour_dd, min_dd], spacing=12),
                 title_f, tag_dd, rec_dd, rec_end_f, err],
                tight=True, spacing=10, width=360, scroll=ft.ScrollMode.AUTO,
            ),
            height=420,
        ),
        actions=[
            ft.TextButton(app.t("cancel"), on_click=lambda e: app._close_dialog(dialog)),
            ft.ElevatedButton(
                app.t("save") if is_edit else app.t("add"),
                bgcolor=C["accent"], color=C["accent_text"], on_click=save,
            ),
        ],
        actions_alignment=ft.MainAxisAlignment.END,
        bgcolor=C["surface"], shape=ft.RoundedRectangleBorder(radius=20),
    )
    app.page.overlay.append(dialog)
    dialog.open = True
    app.page.update()
