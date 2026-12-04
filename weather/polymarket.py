"""Polymarket, только публичное чтение. Никаких ключей, аккаунтов и сделок."""
import json
import re
from datetime import datetime, timezone

import pandas as pd

from . import net

GAMMA = "https://gamma-api.polymarket.com"
CLOB = "https://clob.polymarket.com"


def city_events(city_slug, closed, limit=10):
    """Дневные рынки «Highest temperature in <city> on <date>», свежие первыми."""
    return net.get(f"{GAMMA}/events", {"series_slug": f"{city_slug}-daily-weather",
                                       "closed": str(closed).lower(), "limit": limit,
                                       "order": "endDate", "ascending": "false"})


def parse_bucket(title):
    """'-4°C' -> (-4.5, -3.5, 'C'); '-5°C or below' -> (-inf, -4.5); '48-49°F' -> (47.5, 49.5, 'F')."""
    unit = "F" if "°F" in title else "C"
    num = r"-?\d+(?:\.\d+)?"
    rng = re.match(rf"\s*({num})\s*-\s*({num})\s*°", title)
    if rng:
        return float(rng.group(1)) - 0.5, float(rng.group(2)) + 0.5, unit
    x = float(re.match(rf"\s*({num})", title).group(1))
    if "below" in title:
        return -float("inf"), x + 0.5, unit
    if "higher" in title or "above" in title:
        return x - 0.5, float("inf"), unit
    return x - 0.5, x + 0.5, unit


def station(event):
    m = re.search(r"\(([A-Z]{4})\)", event.get("description", ""))
    return m.group(1) if m else None


def event_table(event):
    rows = []
    for m in event["markets"]:
        lo, hi, unit = parse_bucket(m["groupItemTitle"])
        prices = json.loads(m["outcomePrices"]) if m.get("outcomePrices") else [None, None]
        rows.append({"bucket": m["groupItemTitle"], "lo": lo, "hi": hi, "unit": unit,
                     "price_yes": float(prices[0]) if prices[0] is not None else None,
                     "best_bid": m.get("bestBid"), "best_ask": m.get("bestAsk"),
                     "volume": m.get("volumeNum"), "closed": m.get("closed"),
                     "token_yes": json.loads(m["clobTokenIds"])[0]})
    return pd.DataFrame(rows).sort_values("lo").reset_index(drop=True)


def price_history(token_id):
    js = net.get(f"{CLOB}/prices-history", {"market": token_id, "interval": "max", "fidelity": 60})
    h = pd.DataFrame(js.get("history", []))
    if h.empty:
        return pd.Series(dtype=float)
    return pd.Series(h["p"].to_numpy(), index=pd.to_datetime(h["t"], unit="s", utc=True))


def price_at(token_id, when):
    """Последняя цена сделки до момента when. None, если торгов ещё не было."""
    h = price_history(token_id)
    h = h[h.index <= when]
    return float(h.iloc[-1]) if len(h) else None


def utc(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(timezone.utc)
