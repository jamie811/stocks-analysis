"""야후 시세 조회. 종목마다 별도 객체로 받아 동시 요청끼리 데이터가 섞이지 않습니다."""
import threading
import time
from collections import OrderedDict

import yfinance as yf

PERIOD = {"60m": "1mo", "1d": "2y", "1wk": "5y", "1mo": "10y"}
TTL = {"60m": 120, "1d": 120, "1wk": 600, "1mo": 600}
_slots = threading.Semaphore(6)  # 야후에 동시에 보내는 요청 수


class Cache:
    """같은 항목을 동시에 요청하면 한 번만 조회하는 메모리 캐시."""

    def __init__(self, size=800):
        self.size, self.items, self.locks, self.lock = size, OrderedDict(), {}, threading.Lock()

    def _peek(self, key):
        hit = self.items.get(key)
        return hit if hit and hit[0] > time.monotonic() else None

    def get(self, key, ttl, load, empty_ttl=10):
        with self.lock:
            hit = self._peek(key)
            if hit:
                return hit[1]
            entry = self.locks.setdefault(key, [threading.Lock(), 0])
            entry[1] += 1
        try:
            with entry[0]:
                with self.lock:
                    hit = self._peek(key)
                if hit:
                    return hit[1]
                value = load()
                with self.lock:
                    self.items[key] = (time.monotonic() + (empty_ttl if value is None else ttl), value)
                    self.items.move_to_end(key)
                    while len(self.items) > self.size:
                        self.items.popitem(last=False)
                return value
        finally:
            with self.lock:
                entry[1] -= 1
                if not entry[1]:
                    self.locks.pop(key, None)


cache = Cache()


def _fetch(ticker, interval, period):
    for attempt in range(2):
        try:
            with _slots:
                df = yf.Ticker(ticker).history(interval=interval, period=period, auto_adjust=True, timeout=10)
            df = df.dropna(subset=["Open", "High", "Low", "Close"])
            df = df[(df[["Open", "High", "Low", "Close"]] > 0).all(axis=1)]  # 거래정지일의 0원 데이터 제외
            if not df.empty:
                return df[["Open", "High", "Low", "Close", "Volume"]].astype(float)
        except Exception as e:
            print(f"시세 조회 실패 {ticker} {interval}: {type(e).__name__}", flush=True)
        if attempt == 0:
            time.sleep(0.5)
    return None


def history(ticker, interval):
    df = cache.get((ticker, interval), TTL[interval], lambda: _fetch(ticker, interval, PERIOD[interval]))
    return None if df is None else df.copy()


def long_history(ticker):
    """백테스트용 일봉 10년치"""
    df = cache.get((ticker, "10y"), 6 * 3600, lambda: _fetch(ticker, "1d", "10y"))
    return None if df is None else df.copy()


def _info(ticker):
    try:
        with _slots:
            info = yf.Ticker(ticker).info or {}
    except Exception as e:
        print(f"종목 정보 조회 실패 {ticker}: {type(e).__name__}", flush=True)
        info = {}
    keep = ("recommendationKey", "targetMeanPrice", "sharesOutstanding", "currency")
    info = {k: info[k] for k in keep if info.get(k)}
    if "sharesOutstanding" not in info:
        try:
            with _slots:
                shares = yf.Ticker(ticker).fast_info.shares
            if shares:
                info["sharesOutstanding"] = shares
        except Exception:
            pass
    return info or None


def info(ticker):
    return cache.get((ticker, "info"), 6 * 3600, lambda: _info(ticker), empty_ttl=300) or {}


def vix():
    df = cache.get(("^VIX", "vix"), 600, lambda: _fetch("^VIX", "1d", "5d"), empty_ttl=60)
    return None if df is None else float(df["Close"].iloc[-1])
