"""코스피/코스닥 종목명 → 야후 티커 변환."""
import io
import re
import threading
import time
import zipfile

import requests

URLS = {
    "KS": "https://new.real.download.dws.co.kr/common/master/kospi_code.mst.zip",
    "KQ": "https://new.real.download.dws.co.kr/common/master/kosdaq_code.mst.zip",
}
TICKER = re.compile(r"^[A-Z0-9^][A-Z0-9.\-=^]{0,14}$")

by_name, by_code = {}, {}


def key(text):
    return text.strip().upper().replace(" ", "")


def parse(content, market):
    names, codes = {}, {}
    for line in content.split(b"\n"):
        if len(line) < 61:
            continue
        try:
            code = line[0:9].decode("ascii").strip()
            name = line[21:61].decode("cp949").strip()
        except UnicodeDecodeError:
            continue
        code = code[1:7] if len(code) >= 7 else code
        if name and code:
            names[key(name)] = f"{code}.{market}"
            codes[code] = (name, market)
    return names, codes


def load():
    global by_name, by_code
    names, codes = {}, {}
    for market, url in URLS.items():
        res = requests.get(url, timeout=20)
        res.raise_for_status()
        with zipfile.ZipFile(io.BytesIO(res.content)) as zf:
            n, c = parse(zf.read(zf.namelist()[0]), market)
        if not n:
            raise ValueError(f"{market} 종목이 비어 있음")
        names.update(n)
        codes.update(c)
    by_name, by_code = names, codes
    print(f"종목 목록 {len(codes)}개 로드", flush=True)


def _loop():
    while True:
        try:
            load()
            time.sleep(24 * 3600)
        except Exception as e:
            print(f"종목 목록 로드 실패, 1분 뒤 재시도: {e}", flush=True)
            time.sleep(60)


def start():
    threading.Thread(target=_loop, daemon=True).start()


def resolve(keyword):
    """시도할 야후 티커 목록. 시장을 모르는 6자리 코드는 코스피, 코스닥 순으로 시도합니다."""
    k = key(keyword)
    if k in by_name:
        return [by_name[k]]
    base = k[:-3] if k.endswith((".KS", ".KQ")) else k
    if base in by_code:
        return [f"{base}.{by_code[base][1]}"]
    if base != k:
        return [k]
    if k.isdigit() and len(k) == 6:
        return [f"{k}.KS", f"{k}.KQ"]
    return [k] if TICKER.match(k) else []


def name_of(ticker):
    return by_code.get(ticker[:-3], (ticker,))[0] if is_korean(ticker) else ticker


def is_korean(ticker):
    return ticker.endswith((".KS", ".KQ"))
