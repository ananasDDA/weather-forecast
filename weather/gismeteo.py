"""Парсер страниц gismeteo.ru.

Правила сайта (редакция от 20.11.2024, п. 2.2.2) запрещают автоматизированный сбор данных.
Поэтому основной режим такой. Человек сам сохраняет страницу в браузере, парсер читает файл.
Загрузка из сети есть, но выключена, пока нет письменного разрешения Гисметео.
Источник данных указывать обязательно, например «Данные gismeteo.ru от 04.12.2026, 14:00».
"""
import logging
import time
import urllib.robotparser
from datetime import date, datetime, timedelta, timezone

from bs4 import BeautifulSoup

from . import net

log = logging.getLogger(__name__)

BASE = "https://www.gismeteo.ru"
DELAY_SECONDS = 10
MONTHS = {"янв": 1, "фев": 2, "мар": 3, "апр": 4, "мая": 5, "май": 5, "июн": 6,
          "июл": 7, "авг": 8, "сен": 9, "окт": 10, "ноя": 11, "дек": 12}


def _val(tag):
    if tag is None or tag.get("value") in (None, ""):
        return None
    v = float(tag["value"])
    if tag.get("from-unit") == "f":
        v = (v - 32) * 5 / 9
    return v


def page_kind(html):
    s = BeautifulSoup(html, "html.parser")
    canon = s.find("link", rel="canonical")
    href = canon["href"] if canon else ""
    if s.select_one(".widget-10-days"):
        return "10-days", href
    if s.select_one(".widget-today"):
        return "main", href
    return "unknown", href


def parse_now(html):
    """Текущая погода с главной страницы города."""
    s = BeautifulSoup(html, "html.parser")
    tab = s.select_one('a.weathertab[href$="/now/"]')
    if tab is None:
        raise ValueError("Не нашёл блок «Сейчас». Возможно, вёрстка сайта изменилась")
    ts = tab.select_one("time-value[timestamp]")
    return {
        "obs_time_utc": datetime.fromtimestamp(int(ts["timestamp"]), timezone.utc).isoformat() if ts else None,
        "temp_c": _val(tab.select_one(".weather-value temperature-value")),
        "feels_like_c": _val(tab.select_one(".weather-feel temperature-value")),
        "description": tab.get("data-tooltip"),
    }


def parse_days(html, saved_on):
    """Прогноз по дням со страницы «10 дней». saved_on это дата сохранения страницы."""
    s = BeautifulSoup(html, "html.parser")
    w = s.select_one(".widget-10-days")
    if w is None:
        raise ValueError("Не нашёл виджет на 10 дней. Нужна страница вида /weather-moscow-4368/10-days/")

    first = w.select_one(".widget-row-date .row-item .date").get_text(" ", strip=True).split()
    d, mon = int(first[0]), MONTHS[first[1][:3]]
    year = saved_on.year + (1 if mon < saved_on.month - 6 else 0)
    start = date(year, mon, d)

    temps = w.select(".widget-row-chart-temperature-air .value")
    icons = w.select(".widget-row-icon .row-item")
    winds = w.select(".widget-row-wind .row-item")
    precs = w.select(".widget-row-precipitation-bars .row-item")
    press = w.select(".widget-row-chart-pressure .value")
    hums = w.select(".widget-row-humidity .row-item")

    rows = []
    for i, t in enumerate(temps):
        p = press[i] if i < len(press) else None
        wind = winds[i] if i < len(winds) else None
        rows.append({
            "target_date": (start + timedelta(days=i)).isoformat(),
            "lead_days": (start + timedelta(days=i) - saved_on).days,
            "tmax_c": _val(t.select_one(".maxt temperature-value")),
            "tmin_c": _val(t.select_one(".mint temperature-value")),
            "description": icons[i].get("data-tooltip") if i < len(icons) else None,
            "precip_mm": _val(precs[i].select_one("precipitation-value")) if i < len(precs) else None,
            "wind_ms": _val(wind.select_one(".wind-speed speed-value")) if wind else None,
            "gust_ms": _val(wind.select_one(".wind-gust speed-value")) if wind else None,
            "pressure_max_mmhg": _val(p.select_one(".maxt pressure-value")) if p else None,
            "pressure_min_mmhg": _val(p.select_one(".mint pressure-value")) if p else None,
            "humidity_pct": float(hums[i].get_text(strip=True)) if i < len(hums) else None,
        })
    return rows


def fetch(path, i_have_permission=False):
    """Скачать страницу. Работает только с явным флагом, то есть после разрешения Гисметео.

    path например "weather-moscow-4368/10-days".
    """
    if not i_have_permission:
        raise PermissionError(
            "Правила gismeteo.ru (п. 2.2.2) запрещают автоматизированный сбор данных. "
            "Сохраните страницу в браузере и используйте parse_* или ingest. "
            "Для учебных целей Гисметео просит сообщить им тему работы, см. README.")
    url = f"{BASE}/{path.strip('/')}/"
    rp = urllib.robotparser.RobotFileParser()
    rp.parse(net.get(f"{BASE}/robots.txt", as_json=False).splitlines())
    if not rp.can_fetch(net.USER_AGENT, url):
        raise PermissionError(f"robots.txt запрещает {url}")
    time.sleep(DELAY_SECONDS)
    log.info("GET %s", url)
    return net.get(url, as_json=False, retries=2)


def offline_pages(folder="data/gismeteo_html"):
    """Страницы без сайта. Сначала сохранённые вручную, иначе синтетический пример из tests/.

    Возвращает html страницы «10 дней», html главной, время сохранения и флаг примера.
    """
    from pathlib import Path
    pages = {page_kind(p.read_text(encoding="utf-8"))[0]: p for p in sorted(Path(folder).glob("*.htm*"))}
    if {"main", "10-days"} <= pages.keys():
        saved = datetime.fromtimestamp(pages["10-days"].stat().st_mtime)
        return pages["10-days"].read_text(encoding="utf-8"), pages["main"].read_text(encoding="utf-8"), saved, False
    log.warning("Сохранённых страниц нет, беру синтетический пример, числа выдуманы")
    tests = Path(__file__).resolve().parent.parent / "tests"
    return ((tests / "sample_10days.html").read_text(encoding="utf-8"), (tests / "sample_main.html").read_text(encoding="utf-8"),
            datetime(2026, 12, 31, 9, 0), True)
