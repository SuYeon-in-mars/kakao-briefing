import json
import os
from datetime import datetime
from zoneinfo import ZoneInfo
import requests

KST = ZoneInfo("Asia/Seoul")
KAKAO_TOKEN_URL = "https://kauth.kakao.com/oauth/token"
KAKAO_SEND_URL = "https://kapi.kakao.com/v2/api/talk/memo/default/send"


def refresh_access_token() -> str:
    """저장된 refresh_token으로 새 access_token을 받아옵니다."""
    rest_api_key = os.environ.get("KAKAO_REST_API_KEY", "").strip()
    refresh_token = os.environ.get("KAKAO_REFRESH_TOKEN", "").strip()
    current_token = os.environ.get("KAKAO_ACCESS_TOKEN", "").strip()

    if not rest_api_key or not refresh_token:
        return current_token

    data = {
        "grant_type": "refresh_token",
        "client_id": rest_api_key,
        "refresh_token": refresh_token,
    }
    resp = requests.post(KAKAO_TOKEN_URL, data=data, timeout=15)
    if resp.ok:
        body = resp.json()
        new_token = body.get("access_token")
        if new_token:
            return new_token
    return current_token


def build_briefing() -> dict:
    """
    기준 시각 구분 예시입니다.
    추후 Investing.com 한국어 수집 코드를 여기에 연결합니다.
    """
    now = datetime.now(KST)
    now_str = now.strftime("%Y-%m-%d %H:%M KST")
    kr_status = "당일 종가" if (now.hour > 15 or (now.hour == 15 and now.minute >= 30)) else "당일 장중"

    return {
        "as_of": now_str,
        "kospi": ("2,520.40", "+0.62%", kr_status, now_str),
        "kosdaq": ("718.15", "+0.95%", kr_status, now_str),
        "dow": ("44,180.20", "-0.28%", "직전 거래일 종가", "2026-12-04 16:00 EST"),
        "nasdaq": ("19,640.80", "+0.41%", "직전 거래일 종가", "2026-12-04 16:00 EST"),
        "us10y": ("4.215%", "-0.032%p", "조회 시점 최신", now_str),
        "chart_url": os.environ.get("CHART_URL", "https://example.com").strip(),
    }


def format_message(d: dict) -> str:
    return "\n".join([
        "[15:00 증시·국채금리 브리핑]",
        f"기준: {d['as_of']} (출처: Investing.com KR 우선)",
        "",
        f"• 코스피: {d['kospi'][0]} ({d['kospi'][1]}) | {d['kospi'][2]} [{d['kospi'][3]}]",
        f"• 코스닥: {d['kosdaq'][0]} ({d['kosdaq'][1]}) | {d['kosdaq'][2]} [{d['kosdaq'][3]}]",
        f"• 다우: {d['dow'][0]} ({d['dow'][1]}) | {d['dow'][2]} [{d['dow'][3]}]",
        f"• 나스닥: {d['nasdaq'][0]} ({d['nasdaq'][1]}) | {d['nasdaq'][2]} [{d['nasdaq'][3]}]",
        f"• 미 10년물: {d['us10y'][0]} ({d['us10y'][1]}) | {d['us10y'][2]} [{d['us10y'][3]}]",
        "",
        "1년 캔들(5종) & 통합 비교(2종: 미10년물·다우·나스닥 / 미10년물·코스닥·코스피)",
    ])


def send_to_me(access_token: str, text: str, web_url: str) -> None:
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/x-www-form-urlencoded",
    }
    template = {
        "object_type": "text",
        "text": text[:900],
        "link": {
            "web_url": web_url,
            "mobile_web_url": web_url,
        },
        "button_title": "차트 보기",
    }
    payload = {"template_object": json.dumps(template, ensure_ascii=False)}
    resp = requests.post(KAKAO_SEND_URL, headers=headers, data=payload, timeout=15)
    resp.raise_for_status()


def main() -> None:
    token = refresh_access_token()
    if not token:
        raise RuntimeError("KAKAO_ACCESS_TOKEN이 설정되지 않았습니다.")
    briefing = build_briefing()
    msg = format_message(briefing)
    send_to_me(token, msg, briefing["chart_url"])


if __name__ == "__main__":
    main()
