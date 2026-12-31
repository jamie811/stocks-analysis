import threading
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

import backtest
import indicators as ind
import main
import market
import master
from scoring import total_score

BASE = {"293490.KQ": 13000, "028300.KQ": 50000, "005930.KS": 70000, "AAPL": 200, "035900.KQ": 60000, "^VIX": 15}


def frame(base, n=300, seed=1):
    r = np.random.default_rng(seed)
    c = base * np.exp(np.cumsum(r.normal(0, 0.005, n)) * 0.2)
    return pd.DataFrame({"Open": c, "High": c * 1.01, "Low": c * 0.99, "Close": c, "Volume": 1e6},
                        index=pd.date_range("2024-01-01", periods=n))


class FakeTicker:
    missing, info_data, calls = set(), {}, []

    def __init__(self, ticker):
        self.ticker = ticker

    def history(self, interval, period=None, **_):
        FakeTicker.calls.append((self.ticker, interval))
        time.sleep(0.02)
        if self.ticker not in BASE or (self.ticker, interval) in self.missing:
            return pd.DataFrame(columns=["Open", "High", "Low", "Close", "Volume"])
        return frame(BASE[self.ticker], n=2500 if (interval, period) == ("1d", "10y") else 300)

    @property
    def info(self):
        return self.info_data

    @property
    def fast_info(self):
        raise RuntimeError("no data")


@pytest.fixture(autouse=True)
def setup(monkeypatch):
    FakeTicker.missing, FakeTicker.info_data, FakeTicker.calls = set(), {}, []
    monkeypatch.setattr(market.yf, "Ticker", FakeTicker)
    monkeypatch.setattr(market, "cache", market.Cache())
    monkeypatch.setattr(main, "limiter", main.Limiter())
    monkeypatch.setattr(main, "PER_IP", 1000)
    monkeypatch.setattr(main, "TOTAL", 1000)
    stocks = {"293490": ("카카오게임즈", "KQ"), "028300": ("HLB", "KQ"), "005930": ("삼성전자", "KS")}
    monkeypatch.setattr(master, "by_code", stocks)
    monkeypatch.setattr(master, "by_name", {n: f"{c}.{m}" for c, (n, m) in stocks.items()})


client = TestClient(main.app)


def get(keyword, **params):
    return client.get(f"/analyze/{keyword}", params=params).json()


def test_concurrent_requests_do_not_mix():
    names = ["카카오게임즈", "HLB", "삼성전자", "AAPL"] * 5
    with ThreadPoolExecutor(20) as p:
        results = list(p.map(get, names))
    for name, r in zip(names, results):
        assert r["name"] == name
        assert abs(float(r["price"].replace(",", "")) / BASE[r["ticker"]] - 1) < 0.1
    assert len(FakeTicker.calls) == len(set(FakeTicker.calls))  # 같은 조회는 한 번만


def test_kosdaq_ticker_and_currency():
    assert (get("HLB")["ticker"], get("HLB")["currency"]) == ("028300.KQ", "KRW")
    assert get("028300.KS")["ticker"] == "028300.KQ"  # 예전 즐겨찾기 호환
    assert get("035900")["ticker"] == "035900.KQ"  # 목록에 없는 코드도 코스닥까지 확인
    assert get("AAPL")["currency"] == "USD"


def test_missing_weekly_is_not_replaced_by_daily():
    FakeTicker.missing = {("005930.KS", "1wk")}
    r = get("삼성전자", ma_interval="1wk", macd_interval="1wk")
    assert r["indicators"]["MA"] == r["indicators"]["MACD"] == "-"
    assert "이평선" in r["warnings"][0] and "MACD" in r["warnings"][0]
    assert r["score"] is not None
    assert r["strategies"]["long"]["tp"] == "-" and r["trend_status"]["weekly"] == "-"


def test_no_score_when_too_few_indicators():
    FakeTicker.missing = {("005930.KS", "1wk")}
    r = get("삼성전자", ma_interval="1wk", macd_interval="1wk", rsi_interval="1wk")
    assert r["score"] is None


def test_short_data_never_returns_price_as_macd():
    df = frame(340, n=24)
    assert ind.macd(df) is None
    keys = ("MA", "RSI", "Stoch", "MACD", "BB")
    scored = total_score({"1mo": df}, dict.fromkeys(keys, "1mo"), dict.fromkeys(keys, 1))
    assert scored["indicators"]["MACD"] == "-"


def test_each_timeframe_setting_is_used():
    for key in ("rsi", "macd", "stoch", "bb", "ma"):
        market.cache = market.Cache()
        FakeTicker.calls = []
        get("AAPL", **{f"{key}_interval": "1mo"})
        assert ("AAPL", "1mo") in FakeTicker.calls
    assert client.get("/analyze/AAPL", params={"rsi_interval": "5y"}).status_code == 422


def test_target_price_and_turnover():
    r = get("AAPL")
    assert r["turnover"]["rate"] is None and r["analyst"]["target_mean"] == "-"
    market.cache = market.Cache()
    FakeTicker.info_data = {"targetMeanPrice": 400, "recommendationKey": "buy", "sharesOutstanding": 1e8}
    r = get("AAPL")
    assert (r["analyst"]["target_mean"], r["analyst"]["recommendation"], r["turnover"]["rate"]) == ("400.00", "매수", "1.00")


def test_unknown_and_malformed_keywords():
    assert "error" in get("없는회사")
    assert "error" in get("ZZZZ")
    assert "error" in get("A" * 50)


def test_kis_keys_ignored_by_default(monkeypatch):
    monkeypatch.setattr(main.kis, "get_token", lambda *a: pytest.fail("KIS 호출됨"))
    client.get("/analyze/삼성전자", headers={"kis-appkey": "a", "kis-secret": "b"})


def test_live_price_does_not_leak_into_cache(monkeypatch):
    monkeypatch.setattr(main, "ENABLE_KIS", True)
    monkeypatch.setattr(main.kis, "price", lambda *a: 99999.0)
    monkeypatch.setattr(main.kis, "investors", lambda *a: None)
    h = {"kis-appkey": "a", "kis-secret": "b", "kis-access-token": "t"}
    assert client.get("/analyze/삼성전자", headers=h).json()["price"] == "99,999"
    assert get("삼성전자")["price"] != "99,999"


def test_rate_limit_per_visitor(monkeypatch):
    monkeypatch.setattr(main, "PER_IP", 2)
    a, b = {"cf-connecting-ip": "1.1.1.1"}, {"cf-connecting-ip": "2.2.2.2", "origin": "http://localhost:3000"}
    assert [client.get("/analyze/AAPL", headers=a).status_code for _ in range(3)] == [200, 200, 429]
    codes = [client.get("/analyze/AAPL", headers=b) for _ in range(3)]
    assert codes[0].status_code == 200 and codes[2].status_code == 429
    assert codes[2].headers["access-control-allow-origin"] == "http://localhost:3000"


def test_master_parse():
    line = b"005930   " + b"KR7005930003" + "삼성전자".encode("cp949").ljust(40) + b" " * 100
    names, codes = master.parse(line + b"\n", "KS")
    assert names == {"삼성전자": "005930.KS"} and codes == {"005930": ("삼성전자", "KS")}


KEYS = ("MA", "RSI", "Stoch", "MACD", "BB")
WEIGHTS = {"MA": 1.5, "RSI": 1.0, "MACD": 1.0, "Stoch": 0.5, "BB": 1.0}


def prices(n=1500, seed=3, vol=0.02):
    r = np.random.default_rng(seed)
    c = 100 * np.exp(np.cumsum(r.normal(0, vol, n)))
    o = c * np.exp(r.normal(0, 0.005, n))
    return pd.DataFrame({"Open": o, "High": np.maximum(o, c) * 1.01, "Low": np.minimum(o, c) * 0.99, "Close": c, "Volume": 1e6},
                        index=pd.bdate_range("2018-01-03", periods=n))


@pytest.mark.parametrize("mixed", [
    dict.fromkeys(KEYS, "1d"), dict.fromkeys(KEYS, "1wk"), dict.fromkeys(KEYS, "1mo"),
    {"MA": "1wk", "MACD": "1wk", "RSI": "1d", "Stoch": "1d", "BB": "1d"},
])
def test_backtest_score_equals_live_score_on_that_day(mixed):
    """과거 날짜의 점수가, 그날 데이터를 잘라 실제 점수 함수에 넣은 값과 같아야 합니다."""
    df = prices()
    fast = backtest.scores(df, mixed, WEIGHTS)
    checked = 0
    for t in range(900, 1500, 7):
        cut = df.iloc[:t + 1]
        how = {"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}
        frames = {"1d": cut, "1wk": cut.groupby(cut.index.to_period("W-SUN")).agg(how), "1mo": cut.groupby(cut.index.to_period("M")).agg(how)}
        assert fast[t] == total_score(frames, mixed, WEIGHTS)["score"]
        checked += 1
    assert checked > 80


def test_backtest_does_not_see_the_future():
    df, changed = prices(), prices()
    changed.iloc[1000:, :4] *= 5
    mixed = {"MA": "1wk", "MACD": "1mo", "RSI": "1d", "Stoch": "1wk", "BB": "1d"}
    a, b = (backtest.scores(x, mixed, WEIGHTS)[:1000] for x in (df, changed))
    np.testing.assert_array_equal(a, b)


def test_forward_return_buys_next_open():
    df = prices(10)
    r = backtest.forward_returns(df, 5)
    assert r[2] == pytest.approx(df["Close"].iloc[7] / df["Open"].iloc[3] - 1)
    assert np.isnan(r[5:]).all()


def test_simulation_by_hand():
    idx = pd.bdate_range("2024-01-01", periods=6)
    df = pd.DataFrame({"Open": [10, 10, 12, 20, 18, 5], "Close": [10, 11, 13, 19, 18, 5]}, index=idx, dtype=float)
    equity, hold, trades, exposure, is_open = backtest.simulate(df, np.array([80, 50, 20, 50, 50, 50.0]), 0)
    k = 1 - backtest.COST
    assert trades == [pytest.approx(20 / 10 * k * k - 1)]
    assert equity[-1] == pytest.approx(2 * k * k) and not is_open and exposure == pytest.approx(2 / 5)
    assert hold[-1] == pytest.approx(0.5 * k)


def test_random_prices_rarely_look_predictive():
    """무작위 주가에서 '효과 있음'이 자주 나오면 판정이 잘못된 것입니다."""
    results = [backtest.run(prices(2500, seed), {"MA": "1wk", "MACD": "1wk", "RSI": "1d", "Stoch": "1d", "BB": "1d"}, WEIGHTS)["verdict"]["status"] for seed in range(60)]
    assert sum(s in ("better", "worse") for s in results) <= 9, results


def test_backtest_api():
    r = client.get("/backtest/HLB", params={"rsi_interval": "60m"}).json()
    assert r["ticker"] == "028300.KQ" and "60분봉" in r["warnings"][0]
    assert set(r["table"]) == {"buy", "mid", "sell", "all"} and len(r["curve"]) <= 260
    assert r["curve"][-1]["hold"] == pytest.approx((1 + r["hold"]["total"]) * 100, abs=0.1)
    zero = {f"w_{k}": 0 for k in ("ma", "rsi", "macd", "stoch", "bb")}
    assert "가중치" in client.get("/backtest/HLB", params=zero).json()["error"]
    assert "error" in client.get("/backtest/없는회사").json()


def test_score_parts_explain_the_total():
    r = get("AAPL", rsi_interval="1wk", w_rsi=2)
    parts = r["parts"]
    assert set(parts) == set(KEYS) and parts["RSI"]["interval"] == "1wk" and parts["RSI"]["weight"] == 2
    average = sum(p["score"] * p["weight"] for p in parts.values()) / sum(p["weight"] for p in parts.values())
    assert abs(average - r["score"]) <= 1.5


def test_obv_trend():
    up = pd.DataFrame({"Close": range(1, 30), "Volume": 10.0})
    assert ind.obv_trend(up) == "증가" and ind.obv_trend(up.iloc[::-1]) == "감소" and ind.obv_trend(up.head(5)) is None
