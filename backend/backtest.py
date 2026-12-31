"""점수 백테스트.

날짜마다 그날까지의 데이터만으로 점수를 다시 계산합니다. 주봉·월봉도 그날까지 만들어진 부분만 씁니다.
점수는 장 마감 뒤에 알 수 있으므로 매매는 다음 거래일 시가에 하는 것으로 계산합니다.
"""
import numpy as np
import pandas as pd

import indicators as ind

BUY, SELL = 70, 30  # 화면의 매수/매도 시그널 기준과 같습니다.
HORIZONS = (5, 20, 60)
MAIN = 20
COST = 0.0015  # 한 번 사거나 팔 때 드는 비용(수수료·세금·호가 차이) 가정
MIN_DAYS = 250
MIN_SAMPLES = 10
RULES = {"1d": None, "1wk": "W-SUN", "1mo": "M"}


class Bars:
    """날짜별로 '완성된 이전 봉들 + 그날까지의 현재 봉'을 보여주는 뷰."""

    def __init__(self, daily, interval):
        index = daily.index.tz_localize(None) if daily.index.tz is not None else daily.index
        rule = RULES[interval]
        period = np.arange(len(daily)) if rule is None else index.to_period(rule)
        group = daily.groupby(period, sort=False)
        self.i = group.ngroup().to_numpy()
        self.close = daily["Close"].to_numpy()
        self.high = group["High"].cummax().to_numpy()
        self.low = group["Low"].cummin().to_numpy()
        self.done = group.agg({"High": "max", "Low": "min", "Close": "last"}).reset_index(drop=True)

    def prev(self, values, k=1):
        """k번째 이전 완성 봉의 값. 없으면 NaN."""
        values = np.asarray(values, dtype=float)
        j = self.i - k
        return np.where(j >= 0, values[np.maximum(j, 0)], np.nan)

    def closes(self, n):
        """최근 n개 봉의 종가 (행: 날짜)"""
        return np.column_stack([self.prev(self.done["Close"], k) for k in range(n - 1, 0, -1)] + [self.close])


def _ma(b):
    ma20, ma5 = b.closes(20).mean(axis=1), b.closes(5).mean(axis=1)
    p20 = b.prev(b.done["Close"].rolling(20).mean())
    p5 = b.prev(b.done["Close"].rolling(5).mean())
    d = b.close / ma20 * 100
    near = (d >= 95) & (d <= 103)
    score = np.select([near & (p5 < p20) & (ma5 > ma20), near, d >= 110, d <= 90], [100, 90, 20, 40], 50).astype(float)
    return np.where(np.isnan(p20), np.nan, score)


def _rsi(b, n=14):
    diff = b.done["Close"].diff()
    move = b.close - b.prev(b.done["Close"])

    def state(series, now):
        old = b.prev(series.ewm(alpha=1 / n, adjust=False).mean())
        return old + (now - old) / n

    up, down = state(diff.clip(lower=0), np.maximum(move, 0)), state(-diff.clip(upper=0), np.maximum(-move, 0))
    total = up + down
    with np.errstate(divide="ignore", invalid="ignore"):
        rsi = np.where(total == 0, 50, 100 * up / total)
    return np.where(b.i + 1 >= n + 1, 100 - rsi, np.nan)


def _macd(b, fast=12, slow=26, signal=9):
    c = b.done["Close"]

    def step(series, n, now):
        old = b.prev(series.reindex(c.index))
        return old + (now - old) * 2 / (n + 1)

    ef, es = ind._ema(c, fast), ind._ema(c, slow)
    line = (ef - es).dropna()
    sig = ind._ema(line, signal)
    m = step(ef, fast, b.close) - step(es, slow, b.close)
    s = step(sig, signal, m)
    pm, ps = b.prev(line.reindex(c.index)), b.prev(sig.reindex(c.index))
    low = (m < 0) & (s < 0)
    score = np.select([low & (pm < ps) & (m > s), low & (m > s), low, (m > 0) & (m > s), m > 0], [100, 80, 20, 60, 0], 50).astype(float)
    return np.where(np.isnan(s) | np.isnan(ps), np.nan, score)


def _stoch(b, k=14):
    done = b.done
    low = done["Low"].rolling(k).min()
    width = (done["High"].rolling(k).max() - low).replace(0, np.nan)
    fast = (100 * (done["Close"] - low) / width).fillna(50).where(low.notna())
    ks = fast.rolling(3).mean()
    ds = ks.rolling(3).mean()
    lo = np.minimum(b.prev(done["Low"].rolling(k - 1).min()), b.low)
    hi = np.maximum(b.prev(done["High"].rolling(k - 1).max()), b.high)
    with np.errstate(divide="ignore", invalid="ignore"):
        now = np.where(hi == lo, 50, 100 * (b.close - lo) / (hi - lo))
    pk, pd_ = b.prev(ks), b.prev(ds)
    kk = (now + b.prev(fast) + b.prev(fast, 2)) / 3
    dd = (kk + pk + b.prev(ks, 2)) / 3
    score = np.where((kk <= 20) & (pk < pd_) & (kk > dd), 100, np.where((kk >= 80) & (pk > pd_) & (kk < dd), 0, 100 - kk))
    score = score + np.where((b.close < b.prev(done["Close"])) & (kk > pk), 20, 0)
    return np.where(np.isnan(pd_), np.nan, np.clip(score, 0, 100))


def _bb(b):
    w = b.closes(20)
    mid, dev = w.mean(axis=1), w.std(axis=1, ddof=1) * 2
    with np.errstate(divide="ignore", invalid="ignore"):
        pb = np.where(dev == 0, 0.5, (b.close - mid + dev) / (2 * dev))
    return np.clip((1 - pb) * 100, 0, 100)


SCORERS = {"MA": _ma, "RSI": _rsi, "Stoch": _stoch, "MACD": _macd, "BB": _bb}


def scores(daily, intervals, weights):
    bars = {i: Bars(daily, i) for i in set(intervals.values())}
    parts = np.column_stack([SCORERS[k](bars[intervals[k]]) for k in SCORERS])
    w = np.array([weights[k] for k in SCORERS], dtype=float)
    ok = ~np.isnan(parts)
    weight = (ok * w).sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        total = np.where(ok, parts, 0) @ w / weight
    # 모든 지표가 갖춰진 날부터 씁니다. 지표 구성이 날마다 달라지지 않게 하기 위해서입니다.
    return np.where(ok.all(axis=1) & (weight > 0), np.trunc(np.round(total, 9)), np.nan)


def forward_returns(daily, h):
    """다음 거래일 시가에 사서 h번째 거래일 종가에 팔았을 때의 수익률."""
    o, c = daily["Open"].to_numpy(), daily["Close"].to_numpy()
    out = np.full(len(c), np.nan)
    out[:-h] = c[h:] / o[1:len(c) - h + 1] - 1
    return out


def independent(mask, h):
    """보유 기간이 겹치지 않게 셌을 때의 표본 수."""
    count, free = 0, 0
    for t in np.flatnonzero(mask):
        if t >= free:
            count, free = count + 1, t + h
    return count


def compare(returns, mask, h, reps=1000):
    """매수 구간 평균 - 전체 평균과 95% 구간. 연속된 날의 연관성을 살리려고 블록 단위로 재추출합니다."""
    valid = ~np.isnan(returns)
    r, m = returns[valid], mask[valid]
    n, samples = len(r), independent(m, h)
    if samples < MIN_SAMPLES:
        return {"status": "few", "samples": samples}
    block = min(h * 3, n // 3)
    starts = np.random.default_rng(0).integers(0, n, (reps, -(-n // block)))
    pick = ((starts[:, :, None] + np.arange(block)) % n).reshape(reps, -1)[:, :n]
    rr, mm = r[pick], m[pick]
    hits = mm.sum(axis=1)
    diffs = ((rr * mm).sum(axis=1)[hits > 0] / hits[hits > 0]) - rr.mean(axis=1)[hits > 0]
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    status = "better" if lo > 0 else "worse" if hi < 0 else "unclear"
    return {"status": status, "samples": samples, "diff": float(r[m].mean() - r.mean()), "low": float(lo), "high": float(hi)}


def simulate(daily, score, start):
    """70점 이상이면 사고 30점 이하이면 파는 매매. start 다음 거래일 시가부터 시작합니다."""
    o, c = daily["Open"].to_numpy(), daily["Close"].to_numpy()
    cash, shares, entry, equity, trades, held = 1.0, 0.0, 0.0, [], [], 0
    for t in range(start + 1, len(c)):
        signal = score[t - 1]
        if not shares and signal >= BUY:
            entry, shares, cash = cash, cash * (1 - COST) / o[t], 0.0
        elif shares and signal <= SELL:
            cash, shares = shares * o[t] * (1 - COST), 0.0
            trades.append(cash / entry - 1)
        held += shares > 0
        equity.append(cash + shares * c[t])
    hold = c[start + 1:] / o[start + 1] * (1 - COST)
    return np.array(equity), hold, trades, held / len(equity), shares > 0


def _stats(equity, years):
    path = np.concatenate([[1.0], equity])
    return {"total": float(path[-1] - 1), "annual": float(path[-1] ** (1 / years) - 1),
            "drawdown": float((path / np.maximum.accumulate(path) - 1).min())}


def _yearly(index, equity, hold):
    df = pd.DataFrame({"strategy": equity, "hold": hold}, index=index).groupby(index.year).last()
    r = df / df.shift().fillna(1.0) - 1
    return [{"year": int(y), "strategy": float(v.strategy), "hold": float(v.hold)} for y, v in r.iterrows()]


def run(daily, intervals, weights):
    score = scores(daily, intervals, weights)
    usable = np.flatnonzero(~np.isnan(score))
    if len(usable) < MIN_DAYS:
        return None
    start = int(usable[0])
    groups = [("buy", score >= BUY), ("mid", (score > SELL) & (score < BUY)), ("sell", score <= SELL), ("all", ~np.isnan(score))]
    table = {name: {} for name, _ in groups}
    for h in HORIZONS:
        r = forward_returns(daily, h)
        for name, mask in groups:
            v = r[mask & ~np.isnan(r)]
            table[name][str(h)] = {"mean": float(v.mean()), "win": float((v > 0).mean()), "days": len(v),
                                   "samples": independent(mask & ~np.isnan(r), h)} if len(v) else {"mean": None, "win": None, "days": 0, "samples": 0}
    equity, hold, trades, exposure, is_open = simulate(daily, score, start)
    index = daily.index[start + 1:]
    years = max((index[-1] - index[0]).days / 365.25, 0.1)
    points = np.unique(np.linspace(0, len(index) - 1, min(len(index), 260)).round().astype(int))
    return {
        "from": index[0].strftime("%Y-%m-%d"), "to": index[-1].strftime("%Y-%m-%d"),
        "horizon": MAIN, "verdict": compare(forward_returns(daily, MAIN), score >= BUY, MAIN), "table": table,
        "strategy": {**_stats(equity, years), "trades": len(trades), "win": float(np.mean(np.array(trades) > 0)) if trades else None,
                     "exposure": float(exposure), "open": bool(is_open)},
        "hold": _stats(hold, years), "cost": COST,
        "yearly": _yearly(index, equity, hold),
        "curve": [{"date": index[i].strftime("%Y-%m-%d"), "strategy": round(float(equity[i]) * 100, 1), "hold": round(float(hold[i]) * 100, 1)} for i in points],
    }


SAMPLE = ("삼성전자 SK하이닉스 현대차 기아 NAVER 카카오 LG화학 POSCO홀딩스 셀트리온 KB금융 신한지주 한국전력 KT&G 아모레퍼시픽 롯데케미칼 "
          "HLB 035900 에코프로 AAPL MSFT AMZN GOOGL TSLA NVDA INTC BA DIS KO XOM PFE").split()


def main(keywords):
    """여러 종목 점검: docker compose exec api python backtest.py [종목 ...]"""
    import market
    import master

    master.load()
    intervals = {"MA": "1wk", "MACD": "1wk", "RSI": "1d", "Stoch": "1d", "BB": "1d"}  # 화면 기본 설정
    weights = {"MA": 1.5, "MACD": 1.0, "RSI": 1.0, "Stoch": 0.5, "BB": 1.0}
    label = {"few": "표본 부족", "better": "평소보다 높음", "worse": "평소보다 낮음", "unclear": "차이 불분명"}
    diffs, wins, done = [], 0, 0
    for keyword in keywords:
        for ticker in master.resolve(keyword):
            daily = market.long_history(ticker)
            if daily is not None:
                break
        else:
            print(f"{keyword}: 시세 없음")
            continue
        r = run(daily, intervals, weights)
        if r is None:
            print(f"{keyword}: 기간 부족")
            continue
        done += 1
        wins += r["strategy"]["total"] > r["hold"]["total"]
        buy, base = r["table"]["buy"][str(MAIN)], r["table"]["all"][str(MAIN)]
        gap = "" if buy["mean"] is None else f"{(buy['mean'] - base['mean']) * 100:+.1f}%p"
        if buy["samples"] >= MIN_SAMPLES:
            diffs.append(buy["mean"] - base["mean"])
        print(f"{master.name_of(ticker)}: 70점 이상 {MAIN}일 수익률 차이 {gap or '-'} (독립 표본 {buy['samples']}, {label[r['verdict']['status']]}) / "
              f"매매 {r['strategy']['total'] * 100:+.0f}% vs 보유 {r['hold']['total'] * 100:+.0f}%", flush=True)
    if done:
        print(f"\n종목 {done}개 중 매매가 단순 보유보다 나았던 종목: {wins}개")
    if diffs:
        print(f"표본이 충분한 {len(diffs)}개 종목의 평균 차이: {np.mean(diffs) * 100:+.2f}%p, 평소보다 높았던 종목: {sum(d > 0 for d in diffs)}개")


if __name__ == "__main__":
    import sys
    main(sys.argv[1:] or SAMPLE)
