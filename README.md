# who-moved-my-banner  
<sub>2026-12-31  Jonghyun Park w/ Claude</sub>  
Checks campaign landing pages twice a day and tells you when a component quietly disappears.
Products rotating is fine. Sections vanishing is not.

캠페인 기간에는 랜딩 페이지 제품이 수시로 바뀐다. 그건 정상 운영이다. 문제는 **제품군 컴포넌트가 통째로 빠지거나,
틀만 남고 비어 버린 채로 며칠 지나가는 것**이다. 이 도구는 페이지를 하루 두 번 열어 컴포넌트 목록을 기준과 비교하고,
사라지거나 비어 버린 것을 Outlook 메일로 알린다. 새로 생기거나 크게 커진 컴포넌트도 한 번 알린다.

한 페이지에서 여러 곳이 바뀌면 전체 페이지를 AS-WAS / AS-IS 로 나란히 놓고 바뀐 영역에 번호를 붙여 보낸다.
아래는 가상 브랜드 페이지로 만든 예시다 (au 연말 세일에 "Flash Week" 배너가 끼고, 제목마다 "Flash" 가 붙고, 상품 목록이 탭으로 교체된 경우).

![전체 페이지 비교 메일 예시](docs/page_compare_example.png)

- 단일 파일 `who_moved_my_banner.py`. 설정은 전부 상단 `사용자가 바꿔야 하는 부분` 블록.

---

## 1. 준비

- Windows / Python 3.10+ / Chrome 설치
- `pip install -r requirements.txt` (`playwright`, `openpyxl`, `pywin32`)
- `python -m playwright install chromium` (최초 1회. `BROWSER_CHANNEL = "chrome"` 이면 설치된 Chrome 을 쓴다)
- 메일: 클래식 Outlook 데스크톱 앱 설치 (화면에서는 새 Outlook 을 써도 된다. 아래 "Outlook 연결" 참조)

## 2. 설정 (파일 상단)

| 상수 | 의미 |
|---|---|
| `CAMPAIGN_TAG` | 메일 제목, 캡처 파일명, 메일 폴더에 붙는 꼬리표 |
| `URL_XLSX`, `URL_SHEET`, `URL_COL_*` | 대상 URL 을 읽을 워크북 · 시트 · 열 (site, url, 올해/작년 구분). `None` 이면 워크북을 안 읽는다 |
| `URL_YEAR_SKIP` | 이 값인 행(작년 URL 등)은 뺀다 |
| `TARGET_SITES` | 볼 site 코드. 빈 리스트면 시트의 전부 |
| `EXTRA_URLS` / `EXCLUDE_URLS` | 워크북 밖에서 더 볼 `(site, url)` (`TARGET_SITES` 밖 site 도 본다) / 뺄 URL (부분일치) |
| `IGNORE_TYPES` | 컴포넌트로 치지 않을 종류 (여백 컴포넌트 등) |
| `EMPTY_HEIGHT_RATIO`, `EMPTY_MIN_BASE_HEIGHT` | '비어 있음' 높이 기준 |
| `MOSTLY_GONE_RATIO` | 기준의 이 비율 미만만 잡히면 '대부분 사라짐' |
| `MAIL_SUBJECT_PREFIX`, `MAIL_SUBJECT_MAX`, `MAIL_INTRO` | 메일 제목 머리말, 제목에 적는 변화 수, 본문 맨 위 안내 한 줄 |
| `HISTORY_PUBLISH_DIR`, `HISTORY_OLD_SUBDIR` | 누적 기록 HTML 최신본 1개를 둘 폴더와 이전 버전을 옮길 하위 폴더. `None` 이면 안 함 |
| `MAIL_TO` | 받는 사람. 비우면 Outlook 기본 계정 = 나에게만 |
| `MAIL_MOVE_TO_FOLDER` | 받은 알림을 옮길 받은편지함 하위 폴더 (`/` 구분, 없으면 만든다, 비우면 안 옮김) |
| `COMP_SHOTS`, `COMP_SHOT_MAX_HEIGHT`, `COMPARE_IMAGE_WIDTH` | 컴포넌트 캡처 (AS-WAS / AS-IS 비교 이미지) 사용 여부, 캡처 최대 높이, 메일 이미지 폭 |
| `PAGE_COMPARE_MIN`, `PAGE_COMPARE_COL_WIDTH`, `PAGE_COMPARE_MINI_WIDTH`, `PAGE_COMPARE_FONT` | 전체 페이지 비교를 쓰는 최소 변화 수 (0 이면 안 씀), 큰 그림과 오른쪽 작은 그림의 한쪽 폭, 이미지 안 글꼴 |
| `COPY_CHANGE_LOG` | 제목, 첫 배너의 문구가 바뀐 시점을 기록에 남길지 |
| `IMAGE_WAIT_MS`, `CAPTURE_TIMEOUT_MS` | 높이를 재기 전 이미지를 기다리는 상한, 캡처 한 조각의 상한 |
| `CLICK_INFO`, `CLICK_MAX_*`, `SLOT_*`, `BEACON_URL_RE`, `TRACKER_URL_RE` | 없어진 클릭 요소 표 사용 여부와 개수, 콜 값을 재는 상한, 재는 동안 막을 수집 콜과 추적 요청 URL. `TAG_SCRIPT_RE` 는 버튼을 누를 때 통과시킬 태그 스크립트 |
| `SAME_AREA_RATIO` | class 이름과 문구가 같이 바뀌어도 클릭 요소가 이 비율 이상 같으면 같은 영역으로 본다 |
| `AREA_IMAGE_WIDTH`, `AREA_BELOW_PX`, `SPOT_ABOVE_PX`, `SPOT_BELOW_PX` | 영역 전체 비교 그림의 폭과 영역 끝 아래로 더 보여 줄 높이, 없어진 자리를 보여 줄 위, 아래 높이 |
| `CAPTURE_PY`, `CAPTURE_SKIP_KINDS` | 바뀐 페이지를 바로 저장할 페이지 캡처 스크립트 (`None` 이면 안 함), 캡처하지 않을 상태 |
| `GROW_ALERT`, `GROW_MIN_PX`, `GROW_MIN_RATIO` | 새로 생김, 커짐 알림 사용 여부와 커짐 기준 |
| `SHIFT_MIN_PX`, `PAGE_GRID_COLS`, `PAGE_GRID_IMAGE_WIDTH` | 움직인 아래 영역을 적는 최소 높이, 페이지 표의 칸 수와 이미지 폭 |
| `MAIL_ATTACH_HISTORY`, `HISTORY_MAX_MB`, `TARGET_LABEL`, `EXTRA_LABEL` | 누적 기록 HTML 첨부 여부, 크기 상한 (넘으면 오래된 건부터 이미지를 뺀다), APPENDIX 의 구분 이름 |
| `MAX_WORKERS`, `BROWSER_*`, `SCROLL_*` | 브라우저 병렬 수, 스크롤(레이지 로딩) 설정 |
| `COOKIE_CONSENT_SELECTORS`, `COOKIE_WAIT_MS`, `COOKIE_HIDE_CSS` | 쿠키 동의 버튼, 버튼이 뜰 때까지 기다리는 시간, 닫기에 실패해도 캡처 전에 숨길 요소 |

## 3. 실행

```bash
python who_moved_my_banner.py                 # 전체 확인 + 메일
python who_moved_my_banner.py --no-mail       # 메일 없이 결과만
python who_moved_my_banner.py --sites uk,au   # 일부 site 만
python who_moved_my_banner.py --rebaseline uk # 이 site(또는 URL 일부)의 기준을 지금 상태로 다시 잡기
python who_moved_my_banner.py --resend uk     # 이미 알린, 아직 남아 있는 문제를 다시 메일로 (제목에 [재발송])
python who_moved_my_banner.py --list          # 대상 URL 만 출력
```

## 4. 판정

**URL 을 먼저 본다** (v1.10): 다른 URL 로 넘어가면(리다이렉트) 다른 페이지이므로 컴포넌트를 비교하지 않는다. 메일도 보내지 않고 기준도 바꾸지 않는다.

- 같은 페이지 = host(www 제외)와 경로가 같고, 원래 URL 의 쿼리(`?category=tv` 등)가 남아 있음
- 넘어간 페이지는 로그, `_history.csv`(`URL 바뀜` + 넘어간 URL), 기록 HTML 의 APPENDIX 에만 적는다. 열려 있던 알림은 '복구됨' 없이 닫는다
- 원래 URL 로 돌아오면 다시 비교한다. 넘어간 페이지를 계속 보려면 그 URL 을 `EXTRA_URLS` 에 넣거나 `--rebaseline <URL 일부>` 로 받는다

1. 페이지를 열고 끝까지 스크롤해 레이지 로딩 영역을 띄운다.
2. 본문 루트(`#content`, `#container`, `main`)에서 보이는 자식이 3개 이상인 층까지 내려가, 그 자식들을 **컴포넌트**로 본다.
   감싸기만 하는 래퍼(class 에 `wrap`, `responsivegrid`, `aem-Grid`)는 한 층 더 풀어 본다.
   컴포넌트 **종류** = 첫 class 토큰 (예: AEM 의 `pd-g-offer-product-card-list`).
3. 처음 보는 URL 은 지금 상태를 **기준**으로 저장만 한다.
4. 이후 실행은 기준과 비교한다.

| 상태 | 조건 |
|---|---|
| 사라짐 | 종류별 개수가 기준보다 줄었다. 빠진 것은 기준과 지금의 문구(문구가 없으면 이미지 파일명)를 맞춰 보고 짝이 없는 기준 컴포넌트로 짚는다 |
| 비어 있음 | 위처럼 짝지은 같은 종류인데 이미지와 링크가 0개가 됐거나, 높이가 `EMPTY_HEIGHT_RATIO` 미만으로 줄었다 |
| 새로 생김 | 개수가 늘어난 종류에서 기준과 짝이 없는 컴포넌트. 한 번만 알리고 바로 기준에 넣는다 |
| 커짐 | 있던 컴포넌트가 `GROW_MIN_PX` 이상, 그리고 `GROW_MIN_RATIO` 배 이상 높아졌다. 역시 한 번만. 기준을 잴 때 이미지가 덜 떠 있었으면 비교하지 않는다 |
| 교체 | 빠진 영역과 새로 들어온 영역이 같은 자리(앞뒤 영역이 그대로)에 있다. '사라짐 + 새로 생김' 2건 대신 한 건으로, 한 번만 알리고 바로 기준에 넣는다 (v1.11) |
| 대부분 사라짐 | 잡힌 컴포넌트가 기준의 `MOSTLY_GONE_RATIO` 미만 (로드 실패일 수도 있음) |
| 열기 실패 | HTTP 400 이상이거나 컴포넌트를 하나도 못 찾았다 |

메일과 기록 HTML 에는 풀어 쓴 이름과 뜻을 적는다 (v1.11). 위 이름은 `_history.csv`, `_alert_state.json`, `_events.json` 에 쓰는 내부 이름이다.

| 내부 이름 | 메일 표시 | 뜻 |
|---|---|---|
| 사라짐 | 영역 없어짐 | 페이지는 그대로 열리고, 그 안의 이 영역만 없어짐 |
| 새로 생김 | 새 영역 생김 | 전에 없던 영역이 추가됨 |
| 교체 | 영역 내용 교체 | 자리는 그대로, 안의 내용이 다른 것으로 바뀜 |
| 문구 바뀜 | 문구만 바뀜 | 영역과 클릭 요소는 그대로 |
| 비어 있음 | 영역이 비어 있음 | 자리는 있으나 내용이 안 보임 |
| 작아짐, 커짐 | 영역 작아짐, 영역 커짐 | 영역은 그대로, 높이만 크게 바뀜 |

- **제품, 문구, 이미지가 바뀌는 건 문제로 보지 않는다.** 개수, '비었는지', 높이만 본다. 제목과 첫 배너의 문구가 바뀐 시점은 기록에만 남긴다.
- 문제가 보이면 페이지를 **한 번 더 열어** 두 번 다 보일 때만 문제로 친다 (레이지 로딩 오탐 방지). 두 번째에 전체 캡처를 남겨 메일에 첨부한다.
- 기준 갱신: 개수가 같거나 늘어난 종류는 지금 상태로 바꾸고, 줄어든 종류와 비어 버린 컴포넌트는 기준을 그대로 둔다. 의도된 개편이면 `--rebaseline` (그 페이지의 열린 알림은 '복구됨' 없이 지운다).
- 쿠키 동의 창은 늦게 뜨는 사이트가 있어 `COOKIE_WAIT_MS` 까지 기다려 닫고, 그래도 남으면 캡처 전에 `COOKIE_HIDE_CSS` 로 숨긴다. 창이 안 뜨는 사이트는 페이지마다 그만큼 더 걸린다.

## 5. 메일

- 새 문제가 있거나 지난번 문제가 복구되면 메일 1통. 같은 문제는 다시 보내지 않고, 다른 메일에도 적지 않는다 (로그와 `_history.csv` 에만 남는다).
- 메일이 실패하면 '알림 완료' 로 기록하지 않아 다음 실행 때 다시 보낸다.
- 같은 site 의 여러 페이지에서 같은 컴포넌트(같은 문구)가 같은 상태면 **한 건으로 묶고** 페이지 목록을 붙인다. 공통 띠배너 하나가 빠졌을 때 페이지 수만큼 알림이 오지 않게 한다. 전체 캡처도 첫 페이지 1장만 첨부한다.
- 본문 표 아래에 **AS-WAS / AS-IS 비교**: 새 문제마다 직전 실행 때 그 컴포넌트 캡처(찍은 시각 표시, 없으면 기준 캡처)와 지금 캡처를 나란히 넣는다. 사라짐의 AS-IS 는 그 영역이 있던 자리의 지금 모습이고 자리를 띠로 표시한다. 페이지 전체 캡처는 계속 첨부한다.
  - 기준 캡처는 기준을 잡을 때 컴포넌트마다 한 번 찍는다 (위에서 `COMP_SHOT_MAX_HEIGHT` 까지). v1.0 으로 잡은 기준은 다음 실행 때 그 시점 모습으로 채워진다.
- **교체, 커짐은 영역 전체를 줄여서** 보여 준다 (v1.11): AS-WAS 와 AS-IS 를 같은 비율로 줄이고, 영역이 끝나는 자리에 띠와 높이, 그 아래 이어지는 영역까지 넣는다. 4줄이 1줄로 줄어 아래 영역이 올라온 것이 그림에서 바로 보인다.
- **한 페이지에서 여러 곳이 바뀌면 전체 페이지 비교** (v1.7): 바뀐 영역이 `PAGE_COMPARE_MIN`(3)곳 이상이면 건별 그림 대신 한 묶음으로 보낸다
  - 목록 표: AS-WAS / AS-IS / 클릭 요소 칸. 그대로인 단어는 회색, 바뀐 단어만 진하게. 클릭 요소가 있는 새로 생김, 교체는 바탕색과 개수 배지로 강조하고 새로 붙은 link name 앞부분을 적는다
  - 큰 그림: 직전 실행 때 페이지(AS-WAS)와 지금(AS-IS)을 같은 영역끼리 높이를 맞춰 나란히, 바뀐 곳에 번호와 색. 그대로인 곳은 흐리게
  - 오른쪽 작은 그림: 실제 비율로 줄인 페이지 전체. 길이 차이와 밀린 정도를 본다 (`PAGE_COMPARE_MINI_WIDTH`, 0 이면 뺌)
  - 상태 추가: **교체** = 같은 자리에서 컴포넌트 종류만 바뀜, **문구 바뀜** = 제목이나 첫 배너의 문구가 바뀜, **작아짐** = 높이는 크게 줄었지만 문구는 남아 있음
- **문구가 바뀐 시점 기록** (v1.7): 제목, 첫 배너의 문구 변화는 메일이 없는 날에도 `_history.csv` 와 누적 기록 HTML 에 전후 문구로 남긴다. 여러 제목에 똑같이 붙은 단어는 "'Flash' 붙음 5곳" 처럼 묶어 적는다. 문구만 바뀐 것으로는 메일을 보내지 않는다 (`COPY_CHANGE_LOG`)
- 없어진 것이 **클릭 요소인지 아닌지**를 문제 설명과 `_history.csv` 에 적는다. 링크, 버튼이 없는 이미지 배너는 없어져도 끊기는 클릭 데이터가 없다.
- **움직인 아래 영역**: 줄거나 늘어난 높이(px)와 바로 아래 컴포넌트의 종류, 문구, 이미지. 바로 아래에 클릭 요소가 없으면 그 아래 첫 클릭 영역도 넣는다. 같은 site 여러 페이지는 `PAGE_GRID_COLS` 칸 표로 묶는다. 노출, 클릭이 달라질 수 있다는 참고이고 실측이 아니다.
- 비교 이미지 아래에 **없어진 클릭 요소** 표: 버튼 글자, link name, 콜 값(`v26 = …`, `v25`, `p11` 등). 변수 하나에 한 줄, 이벤트는 마지막 줄.
  - Adobe Analytics 태깅 속성(`an-tr|an-ca|an-ac|an-la` 또는 `data-omni-type|data-omni`)을 쓰는 페이지에서만 값이 나온다. 다른 태깅을 쓰면 `CLICK_INFO = False` 로 끈다.
  - 버튼과 태깅은 기준에 저장한다. v1.5 전에 이미 사라진 컴포넌트는 "기준에 기록 없음" 으로 나온다.
  - 라벨이 어느 변수로 가는지는 site 와 태깅 종류마다 한 번 재어 `_tag_slots.json` 에 둔다. 같은 태깅만 붙인 임시 링크를 누르고(메뉴 이동은 페이지 안 `#` 링크를 직접 누른다) 그동안 `BEACON_URL_RE`, `TRACKER_URL_RE` 에 맞는 요청은 막는다. **수집 서버 URL 이 다르면 `BEACON_URL_RE` 를 먼저 맞춘다.** 안 맞으면 클릭이 실제로 수집된다.
  - `data-omni` 태깅이 임시 링크로 콜이 안 나면 화면에 보이는 그 버튼을 직접 누른다 (v1.11). 누르는 동안 `TAG_SCRIPT_RE` 에 맞는 태그 스크립트만 통과시키고 수집, 장바구니, 이동 요청은 모두 막는다. 태그 스크립트 URL 이 다르면 이 값도 맞춘다.
  - 재는 방법을 바꾸면 `SLOT_METHOD` 를 올린다. 이전 방법으로 못 잰 태깅을 다시 잰다.
  - 콜이 안 나온 태깅은 "콜 값 미확인". 처음 한 번은 재느라 실행이 더 걸린다.
- **누적 기록 HTML** 첨부: 지금까지의 건을 최신순으로 쌓은 `history_<CAMPAIGN_TAG>_<YYMMDD>_vN.html` (N = 그날 만든 순서). `HISTORY` 탭은 건별로 접고 펼치고, `APPENDIX` 탭은 확인 대상 URL 과 마지막 확인 결과를 보여 준다. 이미지가 파일 안에 들어 있어 이 파일만 있으면 열린다. Outlook 본문은 접기를 지원하지 않아 첨부로 붙인다.
- 방금 보낸 메일이 받은편지함에 도착할 때까지 기다려 `MAIL_MOVE_TO_FOLDER` 로 옮긴다. 늦으면 다음 실행 때 옮긴다 (제목이 `MAIL_SUBJECT_PREFIX` 로 시작하는 것만).

- **이전 메일 정정** (v1.10): 잘못 나간 알림이 있으면 `output/_notices.json` 에 문구와 지울 건을 적어 둔다. 다음 알림 메일 아래쪽에 한 번 적고, 그때 기록 HTML 에서도 지운다. 발송에 실패하면 다음 메일까지 남는다.
  `{"notices": [{"text": "...", "drop_events": [{"start": "YYYY-MM-DD HH:MM", "url": "https://..."}]}]}`

### 바뀐 페이지 바로 캡처 (v1.11, 선택)

- `CAPTURE_PY` 에 페이지 캡처 스크립트 경로를 넣으면, 새로 바뀐 페이지(문구만 바뀐 페이지 포함)의 URL 을 실행 끝에 `python <CAPTURE_PY> --only-urls <URL> <URL> …` 로 넘겨 띄운다. 기다리지 않고 끝난다. 기본값은 `None`(안 함)이고 캡처 스크립트는 이 repo 에 들어 있지 않다.
- `CAPTURE_SKIP_KINDS` 상태만 있는 페이지, 다른 URL 로 넘어간 페이지, `--no-mail` 실행은 넘기지 않는다. 출력은 `output/_page_capture_launch.log` 에 남는다.

### Outlook 연결 - 클래식, 새 Outlook 공통

- 새 Outlook 은 COM 을 지원하지 않는다. 스크립트는 **창 없는 클래식 `OUTLOOK.EXE`(-Embedding)** 를 띄워 메일을 보낸다.
- 연결 전에 별도 프로세스로 받은편지함 이름을 읽어 응답을 확인하고(`OUTLOOK_PROBE_TIMEOUT_SEC`), 답이 없으면 창 없는 `OUTLOOK.EXE` 만 종료하고 다시 시도한다. 화면의 Outlook 창은 건드리지 않는다.

## 6. 출력 (`output/`)

| 파일 | 내용 |
|---|---|
| `_baseline.json` | URL 별 기준 컴포넌트 목록 (종류, 높이, 이미지 수, 링크 수, 앞부분 글자, 클릭 요소) |
| `_alert_state.json` | 알림 보낸 열린 문제 |
| `_tag_slots.json` | site, 태깅 종류별 콜 값 위치 실측 (지우면 다시 잰다) |
| `history/` | 메일에 첨부한 누적 기록 HTML (버전별로 남긴다) |
| `_events.json` | 누적 기록의 원본 (건별 시작, 끝, 내용, 이미지). 오탐으로 확인된 건은 `kind` 를 `오탐` 으로 바꾸면 건수에서 빠진다 |
| `_notices.json` | 다음 알림 메일에 적을 정정 내용 (보내면 비워진다) |
| `_history.csv` | 실행마다 URL 별 결과 누적 |
| `_run_latest.log` | 마지막 실행 로그 (pythonw 예약 실행은 이것만 남는다) |
| `_page_capture_launch.log` | `CAPTURE_PY` 로 띄운 페이지 캡처의 출력 |
| `shots/` | 문제 페이지 전체 캡처 + 지금 컴포넌트 캡처 |
| `last_pages/` | URL 별 직전 실행의 전체 캡처와 영역 좌표 (다음 실행의 AS-WAS) |
| `baseline_shots/` | 기준 컴포넌트 캡처 (URL 별 폴더). 기준에서 빠진 캡처는 실행 끝에 지운다 |

## 7. 매일 자동 실행 (작업 스케줄러)

```powershell
$dir = "<운영 폴더>"
$act = New-ScheduledTaskAction -Execute "C:\Python314\pythonw.exe" -Argument "`"$dir\who_moved_my_banner.py`"" -WorkingDirectory $dir
$t1  = New-ScheduledTaskTrigger -Daily -At 09:05
$t2  = New-ScheduledTaskTrigger -Daily -At 14:05
$set = New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Minutes 40) -StartWhenAvailable -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName "who_moved_my_banner" -Action $act -Trigger $t1,$t2 -Settings $set
```

- 같은 PC 에서 headless Chrome 을 쓰는 다른 예약 작업과 시간이 겹치지 않게 잡는다.

## 8. 알려진 제약

- **한국 IP 기준** 결과다. 국가별 IP 리다이렉션이 걸리는 사이트는 다르게 보일 수 있다.
- 탭 · 캐러셀 안 숨은 슬라이드는 DOM 에 있으면 개수에 잡히지만, 클릭해야 불러오는 콘텐츠는 못 본다.
- 컴포넌트 종류는 class 이름으로 구분하므로, 사이트가 같은 컴포넌트의 class 이름을 바꾸면 '사라짐' 으로 보일 수 있다. 문구가 같으면(10자 이상) 같은 컴포넌트로 보고 넘어가지만, 문구가 달라도 클릭 요소가 `SAME_AREA_RATIO` 이상 같으면 같은 영역으로 본다. 둘 다 다르면 '교체' 또는 '사라짐' 으로 나온다.

## 버전 이력

- v1.11 (2026-12-31): class 이름과 문구가 같이 바뀐 영역을 사라짐으로 알리던 오탐 수정, 같은 자리의 내용 교체를 한 건으로 알림, 상태 이름과 뜻을 풀어 씀, 없어진 자리의 지금 모습과 영역 전체 비교 그림 추가, `data-omni` 버튼을 직접 눌러 콜 값을 재고 변수당 한 줄로 표시, 바뀐 페이지를 캡처 스크립트로 넘기는 `CAPTURE_PY` 추가
- v1.10 (2026-12-29): 컴포넌트 비교 전에 URL 확인. 다른 URL 로 넘어간 페이지는 비교, 알림, 기준 갱신을 하지 않음. 다음 알림 메일에 정정 내용을 적는 `_notices.json` 추가
- v1.9 (2026-12-24): 메일 제목을 site 별 변화가 바로 보이게 바꾸고 본문 안내 한 줄 추가, 누적 기록 HTML 최신본을 공유 폴더에 두고 이전 버전은 old 로 옮김
- v1.8 (2026-12-24): 전체 페이지 비교의 클릭 요소 배지와 강조 줄 색을 기록 HTML 톤에 맞춤
- v1.7 (2026-12-24): 한 페이지에서 여러 곳이 바뀌면 전체 페이지 AS-WAS / AS-IS 를 나란히 놓고 번호를 표시한다 (전체 길이 작은 그림, 클릭 요소 강조, 바뀐 단어만 진하게), 교체, 문구 바뀜, 작아짐 상태 추가, 문구가 바뀐 시점 기록, 긴 페이지(16,384px 넘음) 캡처가 깨지던 문제, 이미지가 덜 뜬 기준 때문에 커짐으로 잘못 알리던 문제, 방금 보낸 메일을 폴더로 못 옮기던 문제 수정
- v1.6 (2026-12-23): 없어진 것이 클릭 요소인지 아닌지, 줄거나 늘어난 높이만큼 움직인 바로 아래 영역(종류, 문구, 이미지)을 적는다, 새로 생김과 커짐도 알린다, 같은 site 여러 페이지는 표로 묶는다, class 이름만 바뀐 컴포넌트를 사라짐으로 알리던 오탐 수정, 지금까지의 기록을 쌓은 HTML 을 메일마다 첨부
- v1.5 (2026-12-23): 사라졌거나 비어 버린 컴포넌트 안에 있던 클릭 요소의 link name 과 콜 값을 메일에 적는다, '비어 있음' 을 알린 뒤 다음 실행에 '복구됨' 이 잘못 나가던 문제 수정
- v1.4 (2026-12-23): 이미 알린 '계속 문제' 는 메일에 적지 않는다
- v1.3 (2026-12-15): 쿠키 창이 늦게 떠도 기다려 닫고 남으면 숨긴 뒤 찍는다, 사라진 컴포넌트를 순번 대신 문구로 짚는다 (기준 캡처 승계도 같은 방식), 같은 site 여러 페이지의 같은 문제는 메일에 한 건으로 묶는다, `--rebaseline` 한 페이지는 복구 알림을 보내지 않는다
- v1.2 (2026-12-10): `EXTRA_URLS` 는 `TARGET_SITES` 밖 site 라도 본다 (전에는 걸러져 빠졌다)
- v1.1 (2026-12-10): 기준 때 컴포넌트 캡처를 남겨 메일 본문에 기준 / 지금 이미지를 나란히 넣는다, `--resend` 로 남아 있는 문제 다시 보내기
- v1.0 (2026-12-09): 첫 공개. 사라짐 · 비어 있음 · 대부분 사라짐 · 열기 실패 감지, 두 번 확인, 중복 방지 · 복구 알림, 메일 폴더 이동, Outlook 멈춤 감지
