"""Проверка парсера на синтетической разметке. Запуск python tests/test_gismeteo.py или pytest."""
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from weather import gismeteo  # noqa: E402
from weather.polymarket import parse_bucket  # noqa: E402


def test_now():
    r = gismeteo.parse_now((ROOT / "tests/sample_main.html").read_text(encoding="utf-8"))
    assert r["temp_c"] == -2 and r["feels_like_c"] == -6 and r["description"] == "облачно"


def test_days_cross_new_year():
    rows = gismeteo.parse_days((ROOT / "tests/sample_10days.html").read_text(encoding="utf-8"), date(2026, 12, 31))
    assert [r["target_date"] for r in rows] == ["2026-12-31", "2027-01-01"]
    assert rows[0]["tmax_c"] == -1 and rows[1]["tmax_c"] == 0  # 32 °F это 0 °C
    assert rows[1]["lead_days"] == 1 and rows[1]["precip_mm"] == 4.2 and rows[1]["gust_ms"] == 11


def test_page_kind():
    assert gismeteo.page_kind((ROOT / "tests/sample_10days.html").read_text(encoding="utf-8"))[0] == "10-days"


def test_buckets():
    assert parse_bucket("-4°C") == (-4.5, -3.5, "C")
    assert parse_bucket("-5°C or below")[1] == -4.5
    assert parse_bucket("5°C or higher")[0] == 4.5
    assert parse_bucket("48-49°F") == (47.5, 49.5, "F")


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            f()
            print("ok", name)
