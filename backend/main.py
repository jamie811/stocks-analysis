"""주식 지표 분석 API"""
import os
import threading
import time
from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, Header, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

import backtest
import indicators as ind
import kis
import market
import master
from scoring import total_score

ENABLE_KIS = os.getenv("ENABLE_KIS", "false").lower() == "true"
ORIGINS = [o.strip().rstrip("/") for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:3000").split(",") if o.strip()]
PER_IP = int(os.getenv("RATE_LIMIT_PER_MINUTE", "20"))
TOTAL = int(os.getenv("RATE_LIMIT_TOTAL_PER_MINUTE", "120"))

Interval = Literal["60m", "1d", "1wk", "1mo"]
pool = ThreadPoolExecutor(max_workers=16)


class Limiter:
    def __init__(self):
        self.hits, self.lock = defaultdict(deque), threading.Lock()

    def allow(self, ip):
        now = time.monotonic()
        with self.lock:
            for k in [k for k, q in self.hits.items() if not q or q[-1] < now - 60]:
                del self.hits[k]
            for k, limit in ((ip, PER_IP), ("*", TOTAL)):
                q = self.hits[k]
                while q and q[0] < now - 60:
                    q.popleft()
                if len(q) >= limit:
                    return False
            self.hits[ip].append(now)
            self.hits["*"].append(now)
            return True


limiter = Limiter()


@asynccontextmanager
async def lifespan(_):
    master.start()
    yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def rate_limit(request: Request, call_next):
    if request.method == "GET" and request.url.path.startswith(("/analyze/", "/backtest/")):
        # 외부 요청은 Cloudflare Tunnel로만 들어오므로 이 헤더를 믿을 수 있습니다.
        ip = request.headers.get("cf-connecting-ip") or request.client.host
        if not limiter.allow(ip):
            return JSONResponse({"error": "요청이 많습니다. 1분 뒤에 다시 시도해주세요."}, status_code=429)
    return await call_next(request)


# 429 응답에도 CORS 헤더가 붙도록 마지막에 추가합니다.
app.add_middleware(CORSMiddleware, allow_origins=ORIGINS, allow_methods=["GET"], allow_headers=["*"])


@app.get("/health")
def health():
    return {"ok": True, "korean_stocks": len(master.by_code), "kis": ENABLE_KIS}


def find(keyword, load):
    """(티커, 일봉, 오류 안내)"""
    candidates = master.resolve(keyword)
    if not candidates:
        hint = "" if master.by_code else " 종목 목록을 불러오는 중이니 6자리 코드로 검색하거나 잠시 후 다시 시도해주세요."
        return None, None, f"'{keyword}' 종목을 찾을 수 없습니다. 정확한 회사명이나 코드를 입력해주세요.{hint}"
    for ticker in candidates:
        df = load(ticker)
        if df is not None:
            return ticker, df, None
    return None, None, "시세를 받지 못했습니다. 종목 코드를 확인하거나 잠시 후 다시 시도해주세요."


def analyst_view(info, price, fmt):
    names = {"buy": "매수", "strong_buy": "강력매수", "hold": "중립", "sell": "매도", "strong_sell": "강력매도", "underperform": "비중축소"}
    target = info.get("targetMeanPrice")
    return {
        "recommendation": names.get(info.get("recommendationKey"), "-"),
        "target_mean": fmt(target) if target else "-",
        "upside": f"{(target - price) / price * 100:.2f}%" if target else "-",
    }


def support_resistance(daily, price, fmt):
    low, high = float(daily["Low"].tail(20).min()), float(daily["High"].tail(20).max())
    ma20 = ind.sma(daily, 20)
    top = ma20[0] if ma20 and price < ma20[0] else high
    return {"support": fmt(low), "resistance": fmt(top), "position": int((price - low) / (top - low) * 100) if top > low else 50}


def trend(daily, weekly, price):
    d = ind.sma(daily, 20)
    w = ind.sma(weekly, 20) if weekly is not None else None
    if not d or not w:
        return {"msg": "추세 판단 불가", "color": "gray", "weekly": "-", "daily": "-"}
    up_d, up_w = price > d[0], price > w[0]
    msg, color = {(True, True): ("🚀 대세 상승", "red"), (True, False): ("🌊 눌림목", "blue"),
                  (False, True): ("⚠️ 반등", "yellow"), (False, False): ("📉 하락", "gray")}[(up_w, up_d)]
    return {"msg": msg, "color": color, "weekly": "상승" if up_w else "하락", "daily": "상승" if up_d else "하락"}


def build_prompt(name, ticker, scored, investors, analyst):
    flow = f"개인 {investors['individual']}, 외인 {investors['foreigner']}, 기관 {investors['institution']}" if investors else "정보 없음"
    opinion = f"투자의견 {analyst['recommendation']}, 상승여력 {analyst['upside']}" if analyst["upside"] != "-" else "정보 없음"
    score = f"{scored['score']}점" if scored["score"] is not None else "계산 불가"
    return f"""당신은 '저점 매수(Bottom Fishing)' 및 '기술적 반등'을 전문으로 분석하는 AI 애널리스트입니다.
현재 주가가 바닥권인지, 아니면 추가 하락 위험이 있는지 분석하여 3문장으로 요약해 주세요.

[분석 데이터]
1. 종목: {name} ({ticker})
2. 저점 매수 점수: {score} (100점에 가까울수록 과매도 후 반등 가능성 높음)
3. 감지된 시그널: {', '.join(scored['reasons']) or '특이사항 없음'}
4. 수급 현황(일별): {flow}
5. 월가/증권사 의견: {opinion}

[분석 가이드]
- 시그널(RSI 과매도, 스토캐스틱 골든크로스 등)이 있다면 이를 근거로 반등 가능성을 언급하세요.
- 외인/기관의 수급이 들어오고 있다면 바닥 다지기 신호로 해석하세요.
- 점수가 낮다면 '아직 하락 추세가 강해 바닥을 확인하지 못했다'는 취지로 경고하세요.
- '정보 없음'인 항목은 추측하지 말고 언급하지 마세요.
- 말투는 전문적이고 간결하게 작성하세요."""


@app.get("/analyze/{keyword}")
def analyze(
    keyword: str,
    ma_interval: Interval = "1d", rsi_interval: Interval = "1d", macd_interval: Interval = "1d",
    stoch_interval: Interval = "1d", bb_interval: Interval = "1d",
    w_ma: float = Query(1.5, ge=0, le=3), w_rsi: float = Query(1.0, ge=0, le=3), w_macd: float = Query(1.0, ge=0, le=3),
    w_stoch: float = Query(0.5, ge=0, le=3), w_bb: float = Query(1.0, ge=0, le=3),
    kis_appkey: str = Header(None), kis_secret: str = Header(None), kis_access_token: str = Header(None),
):
    ticker, daily, error = find(keyword, lambda t: market.history(t, "1d"))
    if error:
        return {"error": error}

    korean = master.is_korean(ticker)
    name = master.name_of(ticker)
    intervals = {"MA": ma_interval, "RSI": rsi_interval, "MACD": macd_interval, "Stoch": stoch_interval, "BB": bb_interval}

    others = sorted(({"60m", "1wk"} | set(intervals.values())) - {"1d"})
    jobs = {i: pool.submit(market.history, ticker, i) for i in others}
    info_job, vix_job = pool.submit(market.info, ticker), pool.submit(market.vix)
    frames = {"1d": daily, **{i: j.result() for i, j in jobs.items()}}
    info, vix = info_job.result(), vix_job.result()

    live, investors, auth_info = False, None, {"token": None, "expire": None}
    if ENABLE_KIS and korean and kis_appkey and kis_secret:
        token = kis_access_token
        if not token:
            token, expire = kis.get_token(kis_appkey, kis_secret)
            auth_info = {"token": token, "expire": expire}
        if token:
            current = kis.price(ticker, token, kis_appkey, kis_secret)
            if current:
                for df in frames.values():
                    if df is not None:
                        last = df.index[-1]
                        df.loc[last, "Close"] = current
                        df.loc[last, "High"] = max(df.loc[last, "High"], current)
                        df.loc[last, "Low"] = min(df.loc[last, "Low"], current)
                live = True
            investors = kis.investors(ticker, token, kis_appkey, kis_secret)

    price = float(daily["Close"].iloc[-1])

    def fmt(n):
        return f"{n:,.0f}" if korean else f"{n:,.2f}"

    scored = total_score(frames, intervals, {"MA": w_ma, "RSI": w_rsi, "MACD": w_macd, "Stoch": w_stoch, "BB": w_bb})
    warnings = []
    if scored["missing"]:
        warnings.append(f"데이터가 부족해 점수에서 뺀 지표: {', '.join(scored['missing'])}")
    if scored["score"] is None:
        warnings.append("계산된 지표가 부족해 점수를 표시하지 않습니다.")

    atr = {k: ind.atr(frames[i]) if frames.get(i) is not None else None for k, i in (("scalp", "60m"), ("swing", "1d"), ("long", "1wk"))}
    strategies = {
        k: {"tp": fmt(price + atr[k] * m), "sl": fmt(max(0, price - atr[k] * m))} if atr[k] else {"tp": "-", "sl": "-"}
        for k, m in (("scalp", 1), ("swing", 2), ("long", 3))
    }
    obv = ind.obv(daily)
    volume, shares = float(daily["Volume"].iloc[-1]), info.get("sharesOutstanding")
    rate = volume / shares * 100 if shares else None
    analyst = analyst_view(info, price, fmt)

    return {
        "ticker": ticker, "name": name, "price": fmt(price),
        "currency": "KRW" if korean else info.get("currency", "USD"),
        "score": scored["score"], "reasons": scored["reasons"], "warnings": warnings,
        "indicators": {**scored["indicators"], "OBV": f"{obv:,.0f}" if obv is not None else "-"},
        "strategies": strategies,
        "turnover": {"rate": f"{rate:.2f}" if rate is not None else None, "msg": "-" if rate is None else "활발" if rate > 1 else "조용"},
        "real_time": live,
        "vix": {"score": f"{vix:.2f}", "msg": "공포" if vix >= 20 else "평온"} if vix is not None else None,
        "trend_status": trend(daily, frames.get("1wk"), price),
        "analyst": analyst, "investors": investors, "auth_info": auth_info,
        "sr": support_resistance(daily, price, fmt),
        "ai_prompt": build_prompt(name, ticker, scored, investors, analyst),
    }


@app.get("/backtest/{keyword}")
def run_backtest(
    keyword: str,
    ma_interval: Interval = "1d", rsi_interval: Interval = "1d", macd_interval: Interval = "1d",
    stoch_interval: Interval = "1d", bb_interval: Interval = "1d",
    w_ma: float = Query(1.5, ge=0, le=3), w_rsi: float = Query(1.0, ge=0, le=3), w_macd: float = Query(1.0, ge=0, le=3),
    w_stoch: float = Query(0.5, ge=0, le=3), w_bb: float = Query(1.0, ge=0, le=3),
):
    ticker, daily, error = find(keyword, market.long_history)
    if error:
        return {"error": error}
    intervals = {"MA": ma_interval, "RSI": rsi_interval, "MACD": macd_interval, "Stoch": stoch_interval, "BB": bb_interval}
    warnings = []
    if "60m" in intervals.values():
        intervals = {k: "1d" if v == "60m" else v for k, v in intervals.items()}
        warnings.append("60분봉은 과거 데이터가 짧아 일봉으로 바꿔 계산했습니다. 지금 화면의 점수와 다른 설정의 결과입니다.")
    weights = {"MA": w_ma, "RSI": w_rsi, "MACD": w_macd, "Stoch": w_stoch, "BB": w_bb}
    if not sum(weights.values()):
        return {"error": "가중치가 모두 0이라 검증할 점수가 없습니다."}
    result = backtest.run(daily, intervals, weights)
    if result is None:
        return {"error": "상장 기간이 짧아 검증할 수 없습니다. 지표 계산 기간을 빼고 1년 이상의 데이터가 필요합니다."}
    return {"ticker": ticker, "name": master.name_of(ticker), "warnings": warnings, **result}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8010, reload=True)
