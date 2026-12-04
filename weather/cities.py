"""Города. Координаты берём у аэропорта, по которому Polymarket считает итог."""

CITIES = {
    "moscow": {
        "name": "Москва",
        "gismeteo": "weather-moscow-4368",   # часть адреса страницы на gismeteo.ru
        "lat": 55.5915, "lon": 37.2615,      # аэропорт Внуково
        "tz": "Europe/Moscow",
        "polymarket": "moscow",              # серия moscow-daily-weather
        "station": "UUWW",
    },
}


def city(key):
    if key not in CITIES:
        raise KeyError(f"Нет города {key!r}. Добавьте его в weather/cities.py, есть: {list(CITIES)}")
    return CITIES[key]
