"""Public data adapters. No invented fallback values; date and source stay visible."""

import asyncio
import json
import time
from decimal import Decimal
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from xml.etree import ElementTree


def request(url):
    with urlopen(
        Request(url, headers={"User-Agent": "Mue/4.0 personal planner"}), timeout=12
    ) as response:
        return response.read()


def parse_rates(raw):
    root = ElementTree.fromstring(raw)
    rates = {}
    for row in root.findall("Valute"):
        code = row.findtext("CharCode")
        if code in ("USD", "EUR"):
            value = row.findtext("Value")
            nominal = row.findtext("Nominal")

            if value is None or nominal is None:
                continue

            rates[code] = float(
                Decimal(value.replace(",", "."))
                / Decimal(nominal)
            )
            
    if len(rates) != 2:
        raise ValueError("Неполный ответ Банка России")
    return {"rates": rates, "date": root.attrib["Date"], "source": "Банк России"}


def fetch_rates():
    return parse_rates(request("https://www.cbr.ru/scripts/XML_daily.asp"))


def fetch_weather(city):
    query = urlencode(
        {
            "latitude": city["lat"],
            "longitude": city["lon"],
            "current": "temperature_2m,apparent_temperature,weather_code,wind_speed_10m",
            "wind_speed_unit": "ms",
            "timezone": "auto",
        }
    )
    data = json.loads(request("https://api.open-meteo.com/v1/forecast?" + query))
    current = data["current"]
    if current.get("temperature_2m") is None:
        raise ValueError("Нет данных о температуре")
    return {
        "city": city["name"],
        "current": current,
        "source": "Open-Meteo",
        "date": current["time"],
    }


def search_city(name):
    data = json.loads(
        request(
            "https://geocoding-api.open-meteo.com/v1/search?"
            + urlencode({"name": name, "count": 5, "language": "ru", "format": "json"})
        )
    )
    return [
        {
            "name": r["name"] + ", " + r.get("country", ""),
            "lat": r["latitude"],
            "lon": r["longitude"],
        }
        for r in data.get("results", [])
    ]


def city_config(app):
    try:
        return json.loads(app.db.get_setting("weather_city", ""))
    except (TypeError, ValueError):
        return {"name": "Владивосток", "lat": 43.1155, "lon": 131.8855}


def cached(app, kind):
    if kind in app.live_data:
        return app.live_data[kind]
    try:
        value = json.loads(app.db.get_setting("live_cache." + kind, "{}"))
    except (TypeError, ValueError):
        value = {}
    app.live_data[kind] = value
    return value


async def refresh_live(app, kind=None, force=False):
    async def one(key):
        existing = cached(app, key)
        now = time.time()
        ttl = 1800 if key == "weather" else 21600
        if not force and now - existing.get("fetched", 0) < ttl:
            return
        token = object()
        if not hasattr(app, "_live_tokens"):
            app._live_tokens = {}
        app._live_tokens[key] = token
        city = city_config(app)
        try:
            value = (
                await asyncio.to_thread(fetch_weather, city)
                if key == "weather"
                else await asyncio.to_thread(fetch_rates)
            )
            value.update(fetched=time.time(), error=None)
        except Exception:
            value = {
                **existing,
                "error": "Не удалось обновить. Проверьте подключение.",
                "attempted": now,
            }
        if app._live_tokens.get(key) is not token:
            return
        app.live_data[key] = value
        if value.get("fetched"):
            app.db.set_setting(
                "live_cache." + key, json.dumps(value, ensure_ascii=False)
            )
        callback = app.live_hosts.get(key)
        if callback and app.tab == 0:
            callback()

    await asyncio.gather(
        *(one(k) for k in ([kind] if kind else ["weather", "currency"]))
    )
