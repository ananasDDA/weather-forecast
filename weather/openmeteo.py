"""Open-Meteo. Бесплатно, без ключа, для некоммерческого использования. Лицензия данных CC BY 4.0."""
import pandas as pd

from . import net

ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"
FORECAST = "https://api.open-meteo.com/v1/forecast"
PREVIOUS = "https://previous-runs-api.open-meteo.com/v1/forecast"

DAILY = ["temperature_2m_max", "temperature_2m_min", "temperature_2m_mean", "precipitation_sum",
         "wind_speed_10m_max", "shortwave_radiation_sum", "pressure_msl_mean",
         "cloud_cover_mean", "relative_humidity_2m_mean"]
SHORT = {"temperature_2m_max": "tmax", "temperature_2m_min": "tmin", "temperature_2m_mean": "tmean",
         "precipitation_sum": "precip", "wind_speed_10m_max": "wind", "shortwave_radiation_sum": "radiation",
         "pressure_msl_mean": "pressure", "cloud_cover_mean": "cloud", "relative_humidity_2m_mean": "rh"}


def _daily_frame(js):
    df = pd.DataFrame(js["daily"]).rename(columns=SHORT)
    df["time"] = pd.to_datetime(df["time"])
    return df.set_index("time")


def archive_daily(lat, lon, start, end, tz):
    """Исторические дневные данные (реанализ ERA5 и свежий анализ для последних дней)."""
    js = net.get(ARCHIVE, {"latitude": lat, "longitude": lon, "start_date": str(start),
                           "end_date": str(end), "daily": ",".join(DAILY), "timezone": tz})
    return _daily_frame(js)


def forecast_daily(lat, lon, tz, days=16):
    js = net.get(FORECAST, {"latitude": lat, "longitude": lon, "forecast_days": days, "timezone": tz,
                            "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum"})
    return _daily_frame(js)


def day1_forecast_tmax(lat, lon, start, end, tz):
    """Архив прогнозов, выпущенных примерно за сутки. Максимум часовой температуры за местные сутки."""
    js = net.get(PREVIOUS, {"latitude": lat, "longitude": lon, "start_date": str(start),
                            "end_date": str(end), "hourly": "temperature_2m_previous_day1", "timezone": tz})
    h = pd.DataFrame(js["hourly"])
    h["time"] = pd.to_datetime(h["time"])
    s = h.set_index("time")["temperature_2m_previous_day1"]
    daily = s.resample("D").agg(["max", "count"])
    return daily.loc[daily["count"] == 24, "max"].rename("nwp_day1")


def archive_cached(lat, lon, start, end, tz, cache_dir="data/cache"):
    """То же, что archive_daily, но с CSV-кэшем, чтобы не дёргать API при каждом запуске."""
    from pathlib import Path
    path = Path(cache_dir) / f"archive_{lat}_{lon}_{start}_{end}.csv"
    if path.exists():
        return pd.read_csv(path, index_col=0, parse_dates=True)
    df = archive_daily(lat, lon, start, end, tz)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path)
    return df
