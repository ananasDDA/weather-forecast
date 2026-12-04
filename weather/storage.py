"""SQLite. Каждый запуск добавляет строки с отметкой времени, данные копятся."""
import sqlite3
from pathlib import Path

import pandas as pd

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "weather.sqlite"

SCHEMA = """
CREATE TABLE IF NOT EXISTS gismeteo_now (
    run_ts TEXT, city TEXT, obs_time_utc TEXT, temp_c REAL, feels_like_c REAL,
    description TEXT, source TEXT, UNIQUE(run_ts, city));
CREATE TABLE IF NOT EXISTS gismeteo_forecast (
    run_ts TEXT, city TEXT, target_date TEXT, lead_days INTEGER, tmax_c REAL, tmin_c REAL,
    description TEXT, precip_mm REAL, wind_ms REAL, gust_ms REAL,
    pressure_max_mmhg REAL, pressure_min_mmhg REAL, humidity_pct REAL, source TEXT,
    UNIQUE(run_ts, city, target_date));
CREATE TABLE IF NOT EXISTS openmeteo_forecast (
    run_ts TEXT, city TEXT, target_date TEXT, lead_days INTEGER,
    tmax_c REAL, tmin_c REAL, precip_mm REAL, UNIQUE(run_ts, city, target_date));
"""


def connect(path=DB_PATH):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.executescript(SCHEMA)
    return con


def insert(con, table, rows):
    """INSERT OR IGNORE, чтобы повторный разбор того же файла не плодил дубли. Возвращает число новых строк."""
    if not rows:
        return 0
    cols = list(rows[0])
    sql = f"INSERT OR IGNORE INTO {table} ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})"
    before = con.total_changes
    con.executemany(sql, [tuple(r[c] for c in cols) for r in rows])
    con.commit()
    return con.total_changes - before


def read(con, table):
    return pd.read_sql(f"SELECT * FROM {table}", con)
