# 오후 3시 증시 브리핑 — 카카오톡 자동 발송

매일 오후 3시(평일)에 아래 6개 지표를 카카오톡으로 받습니다.

| 지표 | 야후 심볼 | 기준 |
|---|---|---|
| 미국 10년물 국채금리 | `^TNX` | 직전 거래일 종가 |
| S&P500 지수 | `^GSPC` | 직전 거래일 종가 |
| 나스닥 종합지수 | `^IXIC` | 직전 거래일 종가 |
| 코스피 | `^KS11` | 당일 장중 |
| 코스닥 | `^KQ11` | 당일 장중 |
| 원/달러 환율 | `KRW=X` | 당일 장중 |

오후 3시(KST)는 미국 장이 열리기 전이라, 미국 지표는 직전 거래일 종가를 씁니다.

**카톡으로 오는 것**
- 본문: 6개 항목을 한 줄씩 정리한 표 (카카오 글자수 제한 200자에 맞춘 압축 형태)
- 버튼: `1년 캔들차트 보기` → 매일 새로 만들어지는 차트 페이지로 이동

**차트 페이지에 있는 것**
- 6개 지표 요약 카드
- 개별 1년치 주봉 캔들 차트 6종 (기간 시가/고가/저가/최근값, 고점·저점 표시)
- 통합 비교 차트 2종 (금리 vs S&P500·나스닥 / 금리 vs 코스피·코스닥)
- 캔들 색상 전환(한국식/미국식), 조회 기간 전환(3개월/6개월/1년)

---

## 파일 구성

```
main.py                        시세 수집 → 차트 페이지 생성 → 카카오톡 발송
template.html                  차트 페이지 틀 (건드리지 않아도 됩니다)
docs/index.html                매일 자동으로 새로 써지는 차트 페이지
.github/workflows/daily.yml    매일 오후 3시에 돌리는 설정
```

---

## 설치 — 순서대로 따라하시면 됩니다

### 1단계. 깃허브 저장소 만들기

1. github.com 에 로그인 → 오른쪽 위 `+` → **New repository**
2. 이름은 `market-brief` 처럼 아무거나
3. **Public** 선택 (아래 5단계의 무료 웹페이지 기능을 쓰려면 Public 이어야 합니다. 시세 데이터만 올라가므로 개인정보는 없습니다)
4. **Create repository**
5. 다음 화면에서 **uploading an existing file** 클릭 → 이 폴더의 파일을 통째로 끌어다 놓고 **Commit changes**

> `.github` 폴더는 숨김 폴더라 드래그가 안 될 수 있습니다. 그럴 땐 저장소에서
> **Add file → Create new file** 을 누르고 파일 이름 칸에
> `.github/workflows/daily.yml` 이라고 그대로 친 다음, `daily.yml` 내용을 붙여넣고 저장하세요.

### 2단계. 카카오 앱 준비

전에 구글캘린더 알림 만드실 때 쓰신 카카오 앱이 있으면 **그대로 재사용하시면 됩니다.**
그 앱의 REST API 키와 리프레시 토큰을 3단계에 그대로 넣으세요. 2단계는 건너뛰셔도 됩니다.

새로 만드는 경우:

1. [developers.kakao.com](https://developers.kakao.com) 로그인 → **내 애플리케이션 → 애플리케이션 추가하기**
2. 만든 앱 클릭 → **앱 키** 화면의 **REST API 키**를 복사해 둡니다
3. 왼쪽 **카카오 로그인** → 활성화 **ON**
4. 같은 화면 **Redirect URI** 에 `https://localhost` 를 등록
5. 왼쪽 **카카오 로그인 → 동의항목** → **카카오톡 메시지 전송(talk_message)** 을 **이용 중 동의**로 설정

### 3단계. 리프레시 토큰 받기 (한 번만)

1. 아래 주소의 `REST키` 자리에 2단계에서 복사한 키를 넣어 브라우저 주소창에 붙여넣습니다.

   ```
   https://kauth.kakao.com/oauth/authorize?client_id=REST키&redirect_uri=https://localhost&response_type=code&scope=talk_message
   ```

2. 동의하면 `https://localhost/?code=XXXXX` 로 이동하며 **페이지는 열리지 않습니다. 정상입니다.**
   주소창의 `code=` 뒤 값을 복사하세요.

3. 윈도우 `명령 프롬프트`를 열고 아래를 한 줄로 붙여넣어 실행합니다. `REST키` 와 `복사한코드` 를 바꿔주세요.

   ```
   curl -X POST "https://kauth.kakao.com/oauth/token" -d "grant_type=authorization_code" -d "client_id=REST키" -d "redirect_uri=https://localhost" -d "code=복사한코드"
   ```

4. 결과에서 **`refresh_token`** 값을 복사해 둡니다. (`access_token` 은 금방 만료되니 쓰지 않습니다)

### 4단계. 깃허브에 열쇠 넣기

저장소 → **Settings → Secrets and variables → Actions**

`New repository secret` 을 눌러 2개를 만듭니다.

| 이름 | 값 |
|---|---|
| `KAKAO_REST_API_KEY` | 2단계의 REST API 키 |
| `KAKAO_REFRESH_TOKEN` | 3단계의 refresh_token |

### 5단계. 차트 페이지 주소 만들기

1. 저장소 → **Settings → Pages**
2. **Source** 를 `Deploy from a branch`, 브랜치는 `main`, 폴더는 **`/docs`** 로 지정하고 저장
3. 1~2분 뒤 같은 화면에 주소가 뜹니다 — 예: `https://내아이디.github.io/market-brief/`
4. 저장소 → **Settings → Secrets and variables → Actions → Variables 탭** → `New repository variable`
   - 이름: `CHART_URL`
   - 값: 방금 뜬 주소

> 이 단계를 건너뛰면 카톡은 정상적으로 오고, 차트 버튼만 안 붙습니다.

### 6단계. 바로 한번 돌려보기

저장소 → **Actions** 탭 → 왼쪽 **오후 3시 증시 브리핑** → 오른쪽 **Run workflow** → 초록 버튼

1분쯤 뒤 카카오톡 "나와의 채팅"으로 메시지가 오면 끝입니다.
이후로는 **평일 오후 3시에 자동으로** 옵니다.

---

## 알아두실 점

- **실행 시각**: 깃허브 서버가 붐비면 정각보다 5~20분 늦게 올 수 있습니다. 더 정확한 시각이 필요하면
  `daily.yml` 의 `cron: "0 6 * * 1-5"` 를 `"50 5 * * 1-5"` 처럼 조금 앞당기세요. (`06:00 UTC = 15:00 KST`)
- **리프레시 토큰 유효기간**: 약 2개월입니다. 만료되면 카톡이 안 옵니다. 그럴 땐 3단계만 다시 해서
  `KAKAO_REFRESH_TOKEN` 값을 새로 넣으면 됩니다. 토큰이 자동 갱신된 날은 Actions 로그에
  새 토큰을 알려주는 경고가 뜨니, 그 값으로 바꿔두시면 더 오래갑니다.
- **공휴일**: 한국 증시가 쉬는 날에도 메시지는 옵니다 (직전 거래일 수치가 그대로 표시됩니다).
- **데이터 출처**: 야후 파이낸스입니다. 인베스팅닷컴은 자동 수집을 차단하고 있어 매일 돌리는 용도로는
  쓸 수 없습니다.
- **투자 판단**에 쓰실 때는 수치를 원출처에서 한 번 더 확인하세요.

## 손으로 한 번 돌려보기 (선택)

파이썬이 깔린 컴퓨터에서:

```
python main.py
```

환경변수를 안 넣으면 카톡은 보내지 않고 `docs/index.html` 만 새로 만듭니다.
그 파일을 더블클릭하면 차트를 바로 볼 수 있습니다.
