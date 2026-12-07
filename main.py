"""
매일 오후 3시(KST) 증시·국채금리 브리핑
  1. 야후 파이낸스에서 6개 지표의 1년치 주봉 + 현재가를 가져온다
  2. docs/index.html (표 + 1년치 캔들 차트) 를 다시 만든다
  3. 카카오톡 '나에게 보내기'로 표 요약 + 차트 링크를 보낸다

필요한 환경변수 (GitHub Secrets)
  KAKAO_REST_API_KEY   카카오 개발자센터 > 내 애플리케이션 > REST API 키
  KAKAO_REFRESH_TOKEN  최초 1회 발급받은 리프레시 토큰
  CHART_URL            (선택) 차트 페이지 주소. 없으면 카톡에 링크 버튼을 넣지 않는다
"""

import json
import os
import pathlib
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
HERE = pathlib.Path(__file__).parent
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) market-brief/1.0"}

# 표시 순서와 표기 방식. dp = 소수점 자릿수
SPECS = [
    ("tnx",  "^TNX",  "미국 10년물 국채금리", "미10년",   "미 10년물 금리", "%",  3, "us"),
    ("gspc", "^GSPC", "S&P500 지수",         "S&P500",  "S&P500",        "pt", 2, "us"),
    ("ixic", "^IXIC", "나스닥 종합지수",      "나스닥",   "나스닥",        "pt", 2, "us"),
    ("ks11", "^KS11", "코스피",              "코스피",   "코스피",        "pt", 2, "kr"),
    ("kq11", "^KQ11", "코스닥",              "코스닥",   "코스닥",        "pt", 2, "kr"),
    ("krw",  "KRW=X", "원/달러 환율",         "원달러",   "원달러",        "원", 2, "kr"),
]

TZLABEL = {"us": "EST", "kr": "KST"}


def get_json(url, headers=None, data=None):
    req = urllib.request.Request(url, headers={**UA, **(headers or {})}, data=data)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())


# ---------------------------------------------------------------- 1. 데이터
def fetch(symbol):
    url = ("https://query1.finance.yahoo.com/v8/finance/chart/"
           + urllib.parse.quote(symbol) + "?range=1y&interval=1wk")
    res = get_json(url)["chart"]["result"][0]
    meta, q = res["meta"], res["indicators"]["quote"][0]

    rows = []
    for i, ts in enumerate(res["timestamp"]):
        o, h, l, c = q["open"][i], q["high"][i], q["low"][i], q["close"][i]
        if None in (o, h, l, c):
            continue
        # 같은 주의 중복 봉(실시간 시세가 한 번 더 붙는 경우)은 뒤엣것으로 덮어쓴다
        wk = datetime.fromtimestamp(ts, timezone.utc).strftime("%G-W%V")
        if rows and rows[-1][0] == wk:
            rows[-1] = (wk, ts, o, h, l, c)
        else:
            rows.append((wk, ts, o, h, l, c))

    rows = rows[-52:]
    return meta, rows


def build_payload():
    series, order, failed = {}, [], []
    for key, sym, name, short_kakao, short_chart, unit, dp, tz in SPECS:
        try:
            meta, rows = fetch(sym)
        except Exception as exc:                      # 한 종목이 실패해도 나머지는 보낸다
            failed.append(f"{name} ({exc})")
            continue

        tzname = meta.get("exchangeTimezoneName", "UTC")
        asof = datetime.fromtimestamp(meta["regularMarketTime"], timezone.utc)
        asof_kst = asof.astimezone(KST)
        intraday = asof_kst.date() == datetime.now(KST).date() and tz == "kr"

        series[key] = {
            "key": key, "name": name, "short": short_chart, "unit": unit, "dp": dp,
            "asof": asof.astimezone(timezone(timedelta(hours=9 if tz == "kr" else -5)))
                        .strftime("%Y-%m-%d %H:%M ") + TZLABEL[tz],
            "asofTag": "당일 장중" if intraday else "직전 거래일 종가",
            "last": round(meta["regularMarketPrice"], dp),
            "chgPct": round(meta.get("regularMarketChangePercent", 0.0), 4),
            "chgAbs": round(meta.get("fulldayChange", 0.0), dp + 1),
            "dates": [datetime.fromtimestamp(r[1], timezone.utc).strftime("%Y-%m-%d") for r in rows],
            "o": [round(r[2], dp) for r in rows],
            "h": [round(r[3], dp) for r in rows],
            "l": [round(r[4], dp) for r in rows],
            "c": [round(r[5], dp) for r in rows],
            "_kakao": short_kakao,
        }
        order.append(key)
    return {"order": order, "series": series}, failed


# ---------------------------------------------------------------- 2. 웹페이지
def write_site(payload):
    tpl = (HERE / "template.html").read_text(encoding="utf-8")
    now = datetime.now(KST).strftime("%Y-%m-%d %H:%M KST")
    out = HERE / "docs" / "index.html"
    out.parent.mkdir(exist_ok=True)
    out.write_text(
        tpl.replace("__DATA__", json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
           .replace("__ASOF__", now),
        encoding="utf-8")
    return out


# ---------------------------------------------------------------- 3. 카카오톡
def kakao_text(payload, failed):
    """카카오 text 템플릿은 200자 제한이라 한 줄을 짧게 유지한다."""
    lines = ["[" + datetime.now(KST).strftime("%m/%d %H:%M") + " 증시]"]
    for key in payload["order"]:
        s = payload["series"][key]
        arrow = "▲" if s["chgPct"] > 0 else ("▼" if s["chgPct"] < 0 else "-")
        val = f"{s['last']:,.{s['dp']}f}" + ("%" if s["unit"] == "%" else "")
        if s["unit"] == "%":
            delta = f"{abs(s['chgAbs']):.3f}%p"
        else:
            delta = f"{abs(s['chgPct']):.2f}%"
        lines.append(f"{s['_kakao']} {val} {arrow}{delta}")
    if failed:
        lines.append("(일부 수집 실패)")
    text = "\n".join(lines)
    return text[:197] + "..." if len(text) > 200 else text


def refresh_access_token(rest_key, refresh_token):
    body = urllib.parse.urlencode({
        "grant_type": "refresh_token",
        "client_id": rest_key,
        "refresh_token": refresh_token,
    }).encode()
    res = get_json("https://kauth.kakao.com/oauth/token", data=body)
    return res["access_token"], res.get("refresh_token")


def send_kakao(text, link):
    rest_key = os.environ["KAKAO_REST_API_KEY"]
    access, new_refresh = refresh_access_token(rest_key, os.environ["KAKAO_REFRESH_TOKEN"])
    if new_refresh:
        print("::warning::새 리프레시 토큰이 발급됐습니다. "
              "KAKAO_REFRESH_TOKEN 시크릿을 이 값으로 바꿔주세요: " + new_refresh[:6] + "...")

    template = {"object_type": "text", "text": text}
    if link:
        template["link"] = {"web_url": link, "mobile_web_url": link}
        template["button_title"] = "1년 캔들차트 보기"
    else:
        template["link"] = {}

    body = urllib.parse.urlencode({"template_object": json.dumps(template, ensure_ascii=False)}).encode()
    get_json("https://kapi.kakao.com/v2/api/talk/memo/default/send",
             headers={"Authorization": "Bearer " + access,
                      "Content-Type": "application/x-www-form-urlencoded;charset=utf-8"},
             data=body)


def main():
    payload, failed = build_payload()
    if not payload["order"]:
        raise SystemExit("모든 종목 수집에 실패했습니다: " + "; ".join(failed))

    path = write_site(payload)
    print("차트 페이지 생성:", path)

    text = kakao_text(payload, failed)
    print("카카오톡 본문 (" + str(len(text)) + "자)\n" + text)

    if os.environ.get("KAKAO_REFRESH_TOKEN"):
        send_kakao(text, os.environ.get("CHART_URL", "").strip())
        print("카카오톡 전송 완료")
    else:
        print("KAKAO_REFRESH_TOKEN 이 없어 전송은 건너뜁니다 (페이지만 생성).")

    if failed:
        print("수집 실패:", "; ".join(failed))


if __name__ == "__main__":
    main()
