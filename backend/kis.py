"""한국투자증권 API (선택 기능). ENABLE_KIS=true일 때만 쓰입니다."""
import time

import requests

BASE = "https://openapi.koreainvestment.com:9443"


def get_token(appkey, secret):
    try:
        res = requests.post(f"{BASE}/oauth2/tokenP", timeout=10,
                            json={"grant_type": "client_credentials", "appkey": appkey, "appsecret": secret})
        token = res.json().get("access_token")
        return (token, int(time.time()) + 23 * 3600) if token else (None, None)
    except Exception as e:
        print(f"KIS 토큰 오류: {type(e).__name__}", flush=True)
        return None, None


def _get(path, tr_id, ticker, token, appkey, secret):
    try:
        res = requests.get(
            f"{BASE}/uapi/domestic-stock/v1/quotations/{path}", timeout=10,
            headers={"content-type": "application/json", "authorization": f"Bearer {token}",
                     "appkey": appkey, "appsecret": secret, "tr_id": tr_id},
            params={"fid_cond_mrkt_div_code": "J", "fid_input_iscd": ticker[:-3]})
        data = res.json()
        return data.get("output") if data.get("rt_cd") == "0" else None
    except Exception as e:
        print(f"KIS 조회 오류: {type(e).__name__}", flush=True)
        return None


def price(ticker, *auth):
    out = _get("inquire-price", "FHKST01010100", ticker, *auth)
    try:
        return float(out["stck_prpr"]) or None
    except (TypeError, KeyError, ValueError):
        return None


def investors(ticker, *auth):
    out = _get("inquire-investor", "FHKST01010900", ticker, *auth)
    try:
        t = out[0]
        return {"individual": int(t["prsn_ntby_qty"]), "foreigner": int(t["frgn_ntby_qty"]),
                "institution": int(t["orgn_ntby_qty"]), "date": t.get("stck_bsop_date", "")}
    except (TypeError, KeyError, ValueError, IndexError):
        return None
