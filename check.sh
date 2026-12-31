#!/usr/bin/env bash
# 실제 시세로 점검합니다. 사용법: ./check.sh  또는  ./check.sh https://api.내도메인.com
python3 - "${1:-http://127.0.0.1:8010}" <<'PY'
import json, sys, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

base = sys.argv[1].rstrip("/")

def get(path):
    req = urllib.request.Request(base + path, headers={"User-Agent": "stocks-check/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"}

health = get("/health")
print("서버:", health)
bad = not health.get("ok") or not health.get("korean_stocks")
if not health.get("korean_stocks"):
    print("  [문제] 종목 목록이 비어 있습니다. 방금 켰다면 30초 뒤 다시 실행하세요.")

expect = {"삼성전자": "005930.KS", "카카오게임즈": "293490.KQ", "HLB": "028300.KQ", "035900": "035900.KQ", "AAPL": "AAPL"}
print("동시에 요청한 결과 (증권 앱의 가격과 비교해보세요)")
with ThreadPoolExecutor(5) as pool:
    results = list(pool.map(lambda k: get("/analyze/" + urllib.parse.quote(k)), expect))
for (keyword, ticker), r in zip(expect.items(), results):
    ok = r.get("ticker") == ticker
    bad |= not ok
    if ok:
        empty = [n for n, v in (("회전율", r["turnover"]["rate"]), ("목표주가", r["analyst"]["target_mean"])) if v in (None, "-")]
        print(f"  [정상] {r['name']} {r['price']} {r['currency']} / {r['score']}점", *r["warnings"], f"(빈 항목: {', '.join(empty)})" if empty else "")
    else:
        print(f"  [문제] {keyword}: {r.get('error', r.get('ticker'))}")
print("\n결과:", "문제가 있습니다. 위 내용을 확인하세요." if bad else "모두 정상입니다.")
sys.exit(bad)
PY
