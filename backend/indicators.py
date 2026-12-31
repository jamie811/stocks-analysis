"""기술적 지표 계산. 데이터가 모자라면 틀린 값 대신 None을 돌려줍니다."""
import math

import numpy as np
import pandas as pd


def _rma(s, n):
    return s.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()


def _ema(s, n):
    """처음 n개의 단순평균에서 시작하는 지수이동평균."""
    s = s.dropna()
    if len(s) < n:
        return pd.Series(dtype=float)
    seeded = s.iloc[n - 1:].copy()
    seeded.iloc[0] = s.iloc[:n].mean()
    return seeded.ewm(span=n, adjust=False).mean()


def _ok(*values):
    return all(v is not None and math.isfinite(v) for v in values)


def sma(df, n):
    """(현재값, 직전값)"""
    if len(df) < n + 1:
        return None
    s = df["Close"].rolling(n).mean()
    return float(s.iloc[-1]), float(s.iloc[-2])


def rsi(df, n=14):
    if len(df) < n + 1:
        return None
    diff = df["Close"].diff()
    up = _rma(diff.clip(lower=0), n).iloc[-1]
    down = _rma(-diff.clip(upper=0), n).iloc[-1]
    if not _ok(up, down):
        return None
    if up + down == 0:
        return 50.0
    return float(100 * up / (up + down))


def macd(df, fast=12, slow=26, signal=9):
    """(MACD, 시그널, 직전 MACD, 직전 시그널)"""
    if len(df) < slow + signal:
        return None
    line = (_ema(df["Close"], fast) - _ema(df["Close"], slow)).dropna()
    sig = _ema(line, signal)
    if len(sig) < 2:
        return None
    out = tuple(float(v) for v in (line.iloc[-1], sig.iloc[-1], line.iloc[-2], sig.iloc[-2]))
    return out if _ok(*out) else None


def stoch(df, k=14, d=3, smooth=3):
    """(K, D, 직전 K, 직전 D)"""
    if len(df) < k + d + smooth - 1:
        return None
    low = df["Low"].rolling(k).min()
    width = (df["High"].rolling(k).max() - low).replace(0, np.nan)
    fast = (100 * (df["Close"] - low) / width).fillna(50).where(low.notna())
    ks = fast.rolling(smooth).mean()
    ds = ks.rolling(d).mean()
    out = tuple(float(v) for v in (ks.iloc[-1], ds.iloc[-1], ks.iloc[-2], ds.iloc[-2]))
    return out if _ok(*out) else None


def bbands(df, n=20, std=2.0):
    """(하단, 상단)"""
    if len(df) < n:
        return None
    window = df["Close"].tail(n)
    mid, dev = window.mean(), window.std(ddof=1) * std
    return (float(mid - dev), float(mid + dev)) if _ok(mid, dev) else None


def atr(df, n=14):
    if len(df) < n + 1:
        return None
    prev = df["Close"].shift()
    tr = pd.concat([df["High"] - df["Low"], (df["High"] - prev).abs(), (df["Low"] - prev).abs()], axis=1).max(axis=1)
    tr = tr.iloc[1:]
    seeded = tr.iloc[n - 1:].copy()
    seeded.iloc[0] = tr.iloc[:n].mean()  # 처음은 단순평균에서 시작 (Wilder 방식)
    value = seeded.ewm(alpha=1 / n, adjust=False).mean().iloc[-1]
    return float(value) if _ok(value) else None


def obv(df):
    """누적 거래량(OBV) 시계열"""
    return (np.sign(df["Close"].diff()).fillna(0) * df["Volume"]).cumsum()


def obv_trend(df, days=20):
    """OBV가 days일 전보다 늘었는지"""
    if len(df) < days + 1:
        return None
    line = obv(df)
    change = line.iloc[-1] - line.iloc[-1 - days]
    return "증가" if change > 0 else "감소" if change < 0 else "변화 없음"
