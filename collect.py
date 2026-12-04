"""Сбор данных одним запуском. Удобно ставить в cron.

    python collect.py --city moscow

1. Сохраняет прогноз Open-Meteo на 16 дней в data/weather.sqlite.
2. Разбирает страницы Гисметео, которые вы сохранили в data/gismeteo_html/.
3. С флагами --gismeteo-live --i-have-permission качает страницы сам. Только после разрешения Гисметео.
"""
import argparse
import logging
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from weather import gismeteo, openmeteo, storage
from weather.cities import CITIES, city

HTML_DIR = Path(__file__).resolve().parent / "data" / "gismeteo_html"
log = logging.getLogger("collect")


def save_openmeteo(con, key):
    c = city(key)
    now = datetime.now(ZoneInfo(c["tz"]))
    df = openmeteo.forecast_daily(c["lat"], c["lon"], c["tz"])
    rows = [{"run_ts": now.isoformat(timespec="seconds"), "city": key,
             "target_date": d.date().isoformat(), "lead_days": (d.date() - now.date()).days,
             "tmax_c": r.tmax, "tmin_c": r.tmin, "precip_mm": r.precip} for d, r in df.iterrows()]
    return storage.insert(con, "openmeteo_forecast", rows)


def city_from_href(href, default):
    for key, c in CITIES.items():
        if f"/{c['gismeteo']}/" in href:
            return key
    return default


def ingest_html(con, html, run_ts, default_city, source):
    kind, href = gismeteo.page_kind(html)
    key = city_from_href(href, default_city)
    if kind == "main":
        row = {"run_ts": run_ts.isoformat(timespec="seconds"), "city": key, "source": source,
               **gismeteo.parse_now(html)}
        return storage.insert(con, "gismeteo_now", [row])
    if kind == "10-days":
        rows = [{"run_ts": run_ts.isoformat(timespec="seconds"), "city": key, "source": source, **r}
                for r in gismeteo.parse_days(html, run_ts.date())]
        return storage.insert(con, "gismeteo_forecast", rows)
    log.warning("Пропускаю %s, тип страницы не распознан (canonical=%s)", source, href)
    return 0


def ingest_saved(con, default_city):
    tz = ZoneInfo(city(default_city)["tz"])
    total = 0
    for f in sorted(HTML_DIR.glob("*.htm*")):
        run_ts = datetime.fromtimestamp(f.stat().st_mtime, tz)
        try:
            total += ingest_html(con, f.read_text(encoding="utf-8"), run_ts, default_city, f.name)
        except Exception:
            log.exception("Не удалось разобрать %s", f)
    return total


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--city", default="moscow", choices=list(CITIES))
    ap.add_argument("--gismeteo-live", action="store_true")
    ap.add_argument("--i-have-permission", action="store_true",
                    help="подтверждаю, что Гисметео письменно разрешил автоматический сбор")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

    con = storage.connect()
    log.info("Open-Meteo, новых строк %d", save_openmeteo(con, a.city))
    if a.gismeteo_live:
        c = city(a.city)
        now = datetime.now(ZoneInfo(c["tz"]))
        for page in ("", "10-days"):
            html = gismeteo.fetch(f"{c['gismeteo']}/{page}", i_have_permission=a.i_have_permission)
            n = ingest_html(con, html, now, a.city, f"live:{c['gismeteo']}/{page}")
            log.info("Гисметео live %s, новых строк %d", page or "main", n)
    log.info("Гисметео из файлов, новых строк %d", ingest_saved(con, a.city))


if __name__ == "__main__":
    main()
