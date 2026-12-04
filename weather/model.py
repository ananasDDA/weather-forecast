"""Прогноз максимальной температуры на завтра. Базовые прогнозы и две простые модели."""
import numpy as np
import pandas as pd
from scipy.stats import norm
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import LinearRegression

BASE_COLS = ["tmax", "tmin", "tmean", "precip", "wind", "radiation", "pressure", "cloud", "rh"]


def climatology(df, train_end, window=15):
    """Средний tmax по дню года за обучающие годы, сглаженный скользящим окном."""
    tr = df.loc[:train_end, "tmax"]
    by_doy = tr.groupby(tr.index.dayofyear).mean().reindex(range(1, 367)).interpolate()
    padded = pd.concat([by_doy.iloc[-window:], by_doy, by_doy.iloc[:window]])
    smooth = padded.rolling(window, center=True).mean().iloc[window:-window]
    smooth.index = range(1, 367)
    return smooth


def make_dataset(df, clim):
    """Признаки за день t, цель это tmax дня t+1."""
    X = df[BASE_COLS].copy()
    X["tmax_lag1"] = df["tmax"].shift(1)
    X["tmax_lag2"] = df["tmax"].shift(2)
    X["pressure_change"] = df["pressure"].diff()
    nxt = df.index + pd.Timedelta(days=1)
    X["clim_next"] = clim.loc[nxt.dayofyear].to_numpy()
    X["anom_today"] = df["tmax"] - clim.loc[df.index.dayofyear].to_numpy()
    X["doy_sin"] = np.sin(2 * np.pi * nxt.dayofyear / 365.25)
    X["doy_cos"] = np.cos(2 * np.pi * nxt.dayofyear / 365.25)
    y = df["tmax"].shift(-1).rename("y")
    X.index = nxt  # строка подписана датой, которую прогнозируем
    y.index = nxt
    return X, y


def fit_models(X, y):
    ok = X.notna().all(axis=1) & y.notna()
    lin = LinearRegression().fit(X[ok], y[ok])
    gbm = HistGradientBoostingRegressor(max_iter=300, learning_rate=0.05, random_state=0).fit(X[ok], y[ok])
    return {"Линейная регрессия": lin, "Градиентный бустинг": gbm}


def predict_all(models, X):
    out = pd.DataFrame(index=X.index)
    out["Персистентность"] = X["tmax"]
    out["Климатология"] = X["clim_next"]
    for name, m in models.items():
        ok = X.notna().all(axis=1)
        out.loc[ok, name] = m.predict(X[ok])
    return out


def mae_table(preds, y):
    rows = {}
    for c in preds:
        ok = preds[c].notna() & y.notna()
        err = preds.loc[ok, c] - y[ok]
        rows[c] = {"MAE, °C": err.abs().mean(), "RMSE, °C": np.sqrt((err ** 2).mean()),
                   "доля ошибок ≤ 2 °C": (err.abs() <= 2).mean(), "дней": int(ok.sum())}
    return pd.DataFrame.from_dict(rows, orient="index").sort_values("MAE, °C")


def bucket_probs(mu, sigma, buckets):
    """Вероятности корзин при нормальной ошибке. buckets это список пар (lo, hi) в тех же единицах."""
    p = np.array([norm.cdf(hi, mu, sigma) - norm.cdf(lo, mu, sigma) for lo, hi in buckets])
    return p / p.sum()
