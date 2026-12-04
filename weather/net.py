"""Общий HTTP-клиент: понятный User-Agent, повторы, полный лог ошибок."""
import logging
import time

import requests

log = logging.getLogger(__name__)

USER_AGENT = "weather-forecast-student-project/0.1 (educational, non-commercial)"

session = requests.Session()
session.headers.update({"User-Agent": USER_AGENT, "Accept-Encoding": "gzip"})


def get(url, params=None, retries=4, timeout=60, as_json=True):
    """GET с повторами. При ошибке пишет в лог статус, тело ответа и запрос целиком."""
    last = None
    for attempt in range(1, retries + 1):
        try:
            r = session.get(url, params=params, timeout=timeout)
        except requests.RequestException as e:
            log.warning("GET %s params=%s attempt=%d failed: %s: %s",
                        url, params, attempt, type(e).__name__, e, exc_info=True)
            last = e
        else:
            if r.ok:
                return r.json() if as_json else r.text
            log.warning("GET %s params=%s attempt=%d status=%s body=%s",
                        r.url, params, attempt, r.status_code, r.text)
            last = requests.HTTPError(f"{r.status_code} for {r.url}: {r.text}", response=r)
            if r.status_code in (400, 401, 403, 404):
                break
        time.sleep(2 * attempt)
    raise last
