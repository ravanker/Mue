import flet as ft

from ..live_data import cached, city_config, refresh_live, search_city
from .ui import field, form_body, icon_button, label, primary, widget


def city_dialog(app):
    query = field(app, "Город", city_config(app)["name"].split(",")[0], autofocus=True)
    results = ft.Column(spacing=6)

    async def find():
        import asyncio

        results.controls = [label(app, "Ищем город…", 13, True)]
        app.page.update()
        try:
            cities = await asyncio.to_thread(search_city, (query.value or "").strip())
        except Exception:
            results.controls = [
                label(app, "Не удалось выполнить поиск. Попробуйте позже.", 13)
            ]
            app.page.update()
            return

        def choose(city):
            import json

            app.db.set_setting("weather_city", json.dumps(city, ensure_ascii=False))
            app.live_data["weather"] = {}
            app._close_dialog(dialog)
            app._render_body()
            app.page.run_task(refresh_live, app, "weather", True)

        results.controls = [
            ft.TextButton(city["name"], on_click=lambda e, c=city: choose(c))
            for city in cities
        ] or [label(app, "Город не найден", 13)]
        app.page.update()

    dialog = ft.AlertDialog(
        title=label(app, "Погода в вашем городе", 22, bold=True),
        content=form_body(
            app,
            [
                query,
                primary(
                    app, "Найти", lambda e: app.page.run_task(find), ft.Icons.SEARCH
                ),
                results,
            ],
            height=300,
        ),
        actions=[
            ft.TextButton("Закрыть", on_click=lambda e: app._close_dialog(dialog))
        ],
    )
    app.open_dialog(dialog)


def weather_widget(app):
    host = ft.Container(expand=True)

    def body():
        data = cached(app, "weather")
        current = data.get("current")
        children = []
        if current:
            code = current["weather_code"]
            state = (
                "Ясно"
                if code == 0
                else "Облачно"
                if code <= 3
                else "Туман"
                if code < 50
                else "Дождь"
                if code < 70
                else "Снег"
                if code < 80
                else "Ливни / гроза"
            )
            children = [
                label(app, data["city"], 16, bold=True),
                label(app, f"{current['temperature_2m']:+.0f}°", 44, bold=True),
                label(app, state, 15),
                label(
                    app,
                    f"Ощущается {current['apparent_temperature']:+.0f}° · ветер {current['wind_speed_10m']:g} м/с",
                    12,
                    True,
                ),
                label(app, "Open-Meteo · " + data["date"].replace("T", " "), 11, True),
            ]
        else:
            children = [
                label(app, city_config(app)["name"], 17, bold=True),
                label(
                    app,
                    "Погода недоступна" if data.get("error") else "Загрузка погоды…",
                    16,
                ),
            ]
        if data.get("error"):
            children.append(
                label(
                    app,
                    ("Сохранённые данные. " if current else "") + data["error"],
                    12,
                    True,
                )
            )
        host.content = ft.Column(
            children, scroll=ft.ScrollMode.HIDDEN, spacing=10, expand=True
        )

    def redraw():
        body()
        host.update()

    app.live_hosts["weather"] = redraw
    body()
    return widget(
        app,
        ft.Icons.WB_CLOUDY_OUTLINED,
        host,
        [
            icon_button(
                app,
                ft.Icons.LOCATION_ON_OUTLINED,
                "Выбрать город",
                lambda e: city_dialog(app),
            ),
            icon_button(
                app,
                ft.Icons.REFRESH,
                "Обновить погоду",
                lambda e: app.page.run_task(refresh_live, app, "weather", True),
            ),
        ],
        tone="blue",
    )


def currency_widget(app):
    host = ft.Container(expand=True)

    def body():
        data = cached(app, "currency")
        rates = data.get("rates")
        children = []
        if rates:
            for code, symbol in [("USD", "$"), ("EUR", "€")]:
                children.append(
                    ft.Row(
                        [
                            label(app, symbol, 26, bold=True),
                            label(app, code, 14, True, expand=True),
                            label(app, f"{rates[code]:.2f} ₽", 27, bold=True),
                        ]
                    )
                )
            amount = field(
                app, "Сумма в валюте", "1", keyboard_type=ft.KeyboardType.NUMBER
            )
            result = label(app, "", 13, True)

            def convert(e=None):
                try:
                    import math

                    number = float((amount.value or "").replace(",", "."))
                    if not math.isfinite(number) or number < 0:
                        raise ValueError()
                    result.value = f"USD → {number * rates['USD']:,.2f} ₽   ·   EUR → {number * rates['EUR']:,.2f} ₽"
                except ValueError:
                    result.value = "Введите положительное число"
                if e:
                    app.page.update()

            amount.on_change = convert
            convert()
            children += [
                label(app, "Официальный курс за 1 единицу", 12, True),
                label(app, "Банк России · " + data["date"], 11, True),
                amount,
                result,
            ]
        else:
            children = [
                label(
                    app,
                    "Курсы недоступны" if data.get("error") else "Загрузка курсов…",
                    17,
                )
            ]
        if data.get("error"):
            children.append(
                label(
                    app,
                    ("Сохранённые данные. " if rates else "") + data["error"],
                    12,
                    True,
                )
            )
        host.content = ft.Column(
            children, scroll=ft.ScrollMode.HIDDEN, spacing=12, expand=True
        )

    def redraw():
        body()
        host.update()

    app.live_hosts["currency"] = redraw
    body()
    return widget(
        app,
        ft.Icons.CURRENCY_EXCHANGE,
        host,
        [
            icon_button(
                app,
                ft.Icons.REFRESH,
                "Обновить курсы",
                lambda e: app.page.run_task(refresh_live, app, "currency", True),
            )
        ],
        tone="pink",
    )
