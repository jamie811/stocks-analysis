"""저점 매수 점수. 규칙은 README의 '점수 산출 로직'과 같습니다."""
import indicators as ind

MIN_INDICATORS = 3  # 이보다 적게 계산되면 점수를 내지 않습니다.
NAMES = {"MA": "이평선", "RSI": "RSI", "Stoch": "스토캐스틱", "MACD": "MACD", "BB": "볼린저밴드"}


def score_ma(df):
    m20 = ind.sma(df, 20)
    if not m20 or not m20[0]:
        return None
    price, (ma20, p20) = float(df["Close"].iloc[-1]), m20
    disparity = price / ma20 * 100
    score, msg = 50, None
    if 95 <= disparity <= 103:
        score, msg = 90, "이평선 지지/눌림목"
        ma5, p5 = ind.sma(df, 5)
        if p5 < p20 and ma5 > ma20:
            score, msg = 100, "★ 이평선 골든크로스"
    elif disparity >= 110:
        score, msg = 20, "단기 과열 (이격 과대)"
    elif disparity <= 90:
        score, msg = 40, "역배열 하락세"
    return score, msg, f"이격도 {int(disparity)}%"


def score_rsi(df):
    v = ind.rsi(df)
    if v is None:
        return None
    msg = "RSI 과매도" if v <= 30 else "RSI 과매수" if v >= 70 else None
    return 100 - v, msg, f"{v:.2f}"


def score_stoch(df):
    v = ind.stoch(df)
    if not v:
        return None
    k, d, pk, pd_ = v
    score, msgs = 100 - k, []
    if k <= 20 and pk < pd_ and k > d:
        score = 100
        msgs.append("Stoch 과매도 골든크로스")
    elif k >= 80 and pk > pd_ and k < d:
        score = 0
        msgs.append("Stoch 과매수 데드크로스")
    if df["Close"].iloc[-1] < df["Close"].iloc[-2] and k > pk:
        score += 20
        msgs.append("상승 다이버전스 감지")
    return max(0, min(100, score)), ", ".join(msgs) or None, f"K{k:.1f}/D{d:.1f}"


def score_macd(df):
    v = ind.macd(df)
    if not v:
        return None
    m, s, pm, ps = v
    score, msg = 50, None
    if m < 0 and s < 0:
        if pm < ps and m > s:
            score, msg = 100, "★ MACD 바닥권 골든크로스"
        elif m > s:
            score, msg = 80, "바닥권 상승 시도"
        else:
            score = 20
    elif m > 0:
        score = 60 if m > s else 0
    return score, msg, f"{m:.2f}"


def score_bb(df):
    v = ind.bbands(df)
    if not v:
        return None
    low, high = v
    price = float(df["Close"].iloc[-1])
    pb = (price - low) / (high - low) if high != low else 0.5
    msg = "볼린저 하단" if pb < 0.1 else "볼린저 상단" if pb > 0.9 else None
    return max(0, min(100, (1 - pb) * 100)), msg, f"위치 {int(pb * 100)}%"


SCORERS = {"MA": score_ma, "RSI": score_rsi, "Stoch": score_stoch, "MACD": score_macd, "BB": score_bb}


def total_score(frames, intervals, weights):
    """지표별로 고른 타임프레임의 데이터로 계산해 가중평균을 냅니다."""
    total = weight_sum = 0.0
    computed, values, parts, reasons, missing = 0, {}, {}, [], []
    for key, scorer in SCORERS.items():
        df = frames.get(intervals[key])
        result = scorer(df) if df is not None else None
        if result is None:
            values[key] = "-"
            missing.append(NAMES[key])
            continue
        score, msg, text = result
        values[key] = text
        parts[key] = {"score": round(score), "weight": weights[key], "interval": intervals[key]}
        computed += 1
        total += score * weights[key]
        weight_sum += weights[key]
        if msg:
            reasons.append(msg)
    ok = computed >= MIN_INDICATORS and weight_sum > 0
    return {"score": int(total / weight_sum) if ok else None, "indicators": values, "parts": parts, "reasons": reasons, "missing": missing}
