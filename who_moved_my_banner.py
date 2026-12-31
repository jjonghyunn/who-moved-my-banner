# who_moved_my_banner.py
# 2026-12-31  Jonghyun Park w/ Claude  - v1.11: class 이름과 문구가 같이 바뀌어도 클릭 요소가 거의 같으면 같은 영역으로 본다 (문구 기록만 남기고 알리지 않음).
#                                        같은 자리에서 내용이 갈린 것은 '사라짐 + 새로 생김' 2건 대신 '영역 내용 교체' 1건으로 알린다.
#                                        상태 이름을 풀어 쓰고 뜻을 함께 적는다. 영역이 없어진 건은 그 자리의 지금 모습을, AS-WAS 는 직전 실행 캡처와 시각을 보여 준다.
#                                        내용 교체, 커짐은 영역 전체를 같은 비율로 줄여 길이 차이가 보이게 한다. data-omni 값을 변수마다 나눠 보내는 site 의 콜 값도 잰다.
#                                        바뀐 페이지의 URL 을 따로 둔 페이지 캡처 스크립트에 넘겨 바로 저장할 수 있다 (CAPTURE_PY)
# 2026-12-29  Jonghyun Park w/ Claude  - v1.10: 컴포넌트를 비교하기 전에 URL 부터 본다. 다른 URL 로 넘어가면 다른 페이지이므로 비교, 알림, 기준 갱신을 하지 않는다.
#                                        지난 알림의 정정 내용은 _notices.json 에 적어 두면 다음 알림 메일에 함께 적고, 그 건을 기록 HTML 에서 지운다
# (이전 버전 이력은 git history / GitHub Releases 참조 - 헤더에는 최근 2개 항목만 남긴다)
r"""
who_moved_my_banner - 캠페인 페이지의 컴포넌트가 조용히 사라지거나 비어 버리면 알린다.

왜: 캠페인 기간 중 한 법인 페이지에서 제품군 컴포넌트가 통째로 빠진 채 며칠 지나간 적이 있다.
    제품이 바뀌는 건 정상 운영이지만, 컴포넌트가 사라지는 건 바로 알아야 한다.

흐름:
  1) 대상 URL 을 모은다 - 일정 워크북(URL_XLSX)의 URL 시트에서 TARGET_SITES 의 올해(TY) 행 + EXTRA_URLS
  2) 페이지를 열어 끝까지 스크롤한 뒤 본문의 컴포넌트 목록을 뽑는다
     - 본문 루트(#content, #container, main)에서 보이는 자식이 3개 이상인 층까지 내려가 그 자식들을 컴포넌트로 본다
     - 감싸기만 하는 래퍼(class 에 wrap, responsivegrid, aem-Grid)는 한 층 더 풀어 본다
     - 컴포넌트 종류 = 첫 class 토큰 (예: pd-g-offer-product-card-list). IGNORE_TYPES 는 뺀다
  3) 처음 보는 URL 은 지금 상태를 기준(baseline)으로 저장만 한다
  4) 열린 URL 이 원래 URL 과 다르면(리다이렉트) 다른 페이지로 보고 비교하지 않는다. 기준도 그대로 두고, 원래 URL 로 돌아오면 다시 비교한다
     옮겨 간 페이지를 계속 보려면 그 URL 을 대상에 넣거나, --rebaseline 으로 지금 열리는 페이지를 기준으로 받는다
  5) URL 이 같으면 기준과 비교해 알린다
     - 사라짐: 종류별 개수가 기준보다 줄었다. 어느 것이 빠졌는지는 기준과 지금의 문구(문구가 없으면 이미지 파일명)를
       맞춰 보고 짝이 없는 기준 컴포넌트로 정한다 (같은 문구 먼저, 남은 것은 가장 비슷한 것끼리)
     - 비어 있음: 위처럼 짝지은 같은 종류인데 이미지와 링크가 0개가 됐거나 높이가 EMPTY_HEIGHT_RATIO 미만으로 줄었다
     - 열기 실패: 페이지가 안 열리거나 컴포넌트를 하나도 못 찾았다
     - 교체: 빠진 것과 새로 들어온 것이 같은 자리(앞뒤 영역이 그대로)면 한 건으로 묶는다. 한 번 알리고 바로 기준에 넣는다
     - class 이름이 바뀌었어도 문구가 같거나 클릭 요소가 거의 같으면(SAME_AREA_RATIO) 같은 영역으로 본다
     - 제품, 문구, 이미지가 바뀌는 건 문제로 보지 않는다. 제목과 첫 배너의 문구가 바뀐 시점만 기록에 남긴다 (COPY_CHANGE_LOG)
     - 문제가 보이면 페이지를 한 번 더 열어 두 번 다 보일 때만 문제로 친다 (레이지 로딩 오탐 방지)
  6) 새 문제가 있으면 메일 1통 (받는 사람 MAIL_TO, 비우면 나에게만). 같은 문제는 다시 안 보내고 (다른 메일에도 적지 않는다), 복구되면 다음 메일에 같이 적는다
     - 같은 site 의 여러 페이지에서 같은 컴포넌트(같은 문구)가 같은 상태면 한 건으로 묶고 페이지 목록을 붙인다
     - 문제 페이지는 전체 캡처를 남겨 메일에 첨부한다 (묶인 건은 첫 페이지 1장)
     - 쿠키 동의 창은 뜰 때까지 COOKIE_WAIT_MS 기다려 닫고, 그래도 남으면 캡처 전에 COOKIE_HIDE_CSS 로 숨긴다
     - 본문에 직전 실행 때 캡처(AS-WAS, 없으면 기준 캡처)와 지금 캡처(AS-IS)를 나란히 넣는다. 사라짐은 그 영역이 있던 자리의 지금 모습을 넣는다
     - 한 페이지에서 PAGE_COMPARE_MIN 개 영역 이상이 바뀌면 직전 실행의 전체 캡처(AS-WAS)와 지금(AS-IS)을 나란히 놓고 번호를 표시한다
       기준 캡처는 기준을 잡을 때 컴포넌트마다 한 번 찍어 output/baseline_shots 에 둔다
     - 그 컴포넌트에 있던 클릭 요소의 link name 과 콜 값을 표로 적는다. link name 은 페이지 태깅 속성(an-tr|an-ca|an-ac|an-la, 또는
       data-omni-type|data-omni)이고, 값이 어느 변수(v26, v25, p11, v33 …)로 가는지는 태깅 종류마다 한 번 실제 콜로 재어 TAG_SLOTS_JSON 에 둔다
       잴 때는 같은 태깅만 붙인 임시 링크를 누르고(실제 버튼의 이동, 장바구니 동작 없음) 그동안의 추적 요청은 막아 수집 서버로 보내지 않는다
     - 새로 생기거나 크게 커진 컴포넌트도 한 번 알리고 바로 기준에 넣는다. 늘거나 준 높이만큼 움직인 바로 아래 영역을 같이 적는다
  6) 기준 갱신: 개수가 늘어난 종류는 새 상태를 기준으로 받아들인다. 줄어든 종류와 비어 버린 컴포넌트는 기준을 그대로 둔다

실행:
  python who_moved_my_banner.py                 # 전체 확인 + 메일
  python who_moved_my_banner.py --no-mail       # 메일 없이 결과만
  python who_moved_my_banner.py --sites uk,au   # 일부 site 만
  python who_moved_my_banner.py --rebaseline uk # 이 site(또는 URL 일부)의 기준을 지금 상태로 다시 잡기
  python who_moved_my_banner.py --resend de     # 이 site 의 남아 있는 문제를 다시 메일로 ([재발송])
  python who_moved_my_banner.py --list          # 대상 URL 만 출력
"""
from __future__ import annotations

import argparse
import json
import logging
import re
import shutil
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

# ════════════════════════════════════════════════════════════════════
# 사용자가 바꿔야 하는 부분
# ════════════════════════════════════════════════════════════════════

# ─── 캠페인 ────────────────────────────────────────────────────────
CAMPAIGN_TAG: str = "CAMPAIGN"     # 메일 제목, 캡처 파일명에 붙는 꼬리표

# ─── 대상 URL ──────────────────────────────────────────────────────
# 일정 워크북의 URL 시트에서 올해 행만 읽는다. 비우면(None) 워크북을 안 읽고 EXTRA_URLS 만 본다.
URL_XLSX: Path | None = None   # 예: Path(r"C:\path\to\campaign_schedule.xlsx")
URL_SHEET: str = "URLS"
URL_FIRST_ROW: int = 2
URL_COL_YEAR, URL_COL_SITE, URL_COL_URL = 2, 3, 4     # B=This/Last Year, C=site_code, D=url (1부터)
URL_YEAR_SKIP: str = "LY"                               # 이 값인 행(작년)은 뺀다
# 볼 site (우선순위 높은 국가). 빈 리스트면 시트의 모든 site
TARGET_SITES: list[str] = ["uk", "us", "au"]
# 워크북 밖에서 더 볼 URL [(site, url)] / 뺄 URL (부분일치)
EXTRA_URLS: list[tuple[str, str]] = [("uk", "https://www.example.com/uk/offer/campaign/")]
EXCLUDE_URLS: list[str] = []

# ─── 판정 ──────────────────────────────────────────────────────────
# 컴포넌트로 치지 않을 종류 (여백, 숨은 시스템 요소)
IGNORE_TYPES: list[str] = ["cm-g-blank-space", "blank-space", "iparsys", "floating-sticky"]
MIN_COMPONENT_HEIGHT: int = 40          # 이보다 낮은 요소는 컴포넌트로 안 본다 (px)
EMPTY_HEIGHT_RATIO: float = 0.3         # 기준 높이의 이 비율 미만으로 줄면 '비어 있음'
EMPTY_MIN_BASE_HEIGHT: int = 200        # 기준 높이가 이보다 낮은 컴포넌트(제목 줄 등)는 높이로 판정하지 않는다
SAME_AREA_RATIO: float = 0.6            # class 이름이 바뀐 영역도 클릭 요소가 이 비율 이상 같으면 같은 영역
MOSTLY_GONE_RATIO: float = 0.5          # 컴포넌트가 기준의 이 비율 미만만 잡히면 '대부분 사라짐(로드 실패 가능)'

# ─── 메일 ──────────────────────────────────────────────────────────
MAIL_ON_ISSUE: bool = True
MAIL_SUBJECT_MAX: int = 4               # 제목에 적는 변화 수. 넘으면 "외 N건"
MAIL_TO: str = ""                       # 비우면 Outlook 기본 계정 = 나에게만
MAIL_SUBJECT_PREFIX: str = f"[{CAMPAIGN_TAG} 페이지 변경 알림]"
# 본문 맨 위 안내 한 줄. 비우면 안 넣는다
MAIL_INTRO: str = f"{len(TARGET_SITES)}개 site의 캠페인 페이지를 하루 두 번 확인해, 바뀐 곳이 있을 때만 보냅니다."
# 받은 알림 메일을 옮길 폴더 - 받은편지함 기준 하위 경로("/" 구분). 없으면 만든다. 비우면 안 옮긴다.
# 제목이 MAIL_SUBJECT_PREFIX 로 시작하는 메일만 옮기므로 promo 알림과 섞이지 않는다.
MAIL_MOVE_TO_FOLDER: str = f"Alerts/{CAMPAIGN_TAG} component changes"
MAIL_MOVE_WAIT_SEC: int = 300           # 보낸 메일이 받은편지함에 도착하기를 기다리는 상한(초). 못 오면 다음 실행 때 옮긴다
MAIL_ATTACH_HISTORY: bool = True        # 지금까지의 기록을 쌓은 HTML (history_<CAMPAIGN_TAG>_<YYMMDD>_vN.html) 첨부
TARGET_LABEL: str = "대상"              # 기록 HTML 의 APPENDIX 구분 이름: TARGET_SITES / EXTRA_URLS
EXTRA_LABEL: str = "추가"
# 기록 HTML 최신본 1개를 둘 폴더. 이전 버전은 그 안의 HISTORY_OLD_SUBDIR 로 옮긴다. None 이면 안 함
HISTORY_PUBLISH_DIR: Path | None = None
HISTORY_OLD_SUBDIR: str = "old"
HISTORY_MAX_MB: float = 8               # HTML 이 이 크기를 넘으면 오래된 건부터 이미지를 뺀다
MAIL_ATTACH_SHOTS: bool = True          # 문제 페이지 전체 캡처 첨부
SHOT_JPEG_QUALITY: int = 60
COMP_SHOTS: bool = True                 # 컴포넌트 캡처 (기준 / 지금 비교 이미지)
COMP_SHOT_MAX_HEIGHT: int = 1500        # 컴포넌트 캡처는 위에서 이 높이까지만 (px)
IMAGE_WAIT_MS: int = 8_000              # 높이를 재기 전에 화면 폭 안의 이미지가 다 뜨기를 기다리는 상한
CAPTURE_TIMEOUT_MS: int = 30_000        # 캡처 한 조각을 기다리는 상한
SHIFT_MIN_PX: int = 30                  # 이만큼 이상 늘거나 줄었을 때만 아래 영역이 움직인 것을 적는다
GROW_ALERT: bool = True                 # 새로 생기거나 커진 컴포넌트도 알린다 (한 번만. 바로 기준에 들어간다)
GROW_MIN_PX: int = 200                  # 있던 컴포넌트가 이만큼 이상, 그리고 GROW_MIN_RATIO 배 이상 커져야 '커짐'
GROW_MIN_RATIO: float = 1.5
PAGE_GRID_COLS: int = 3                 # 같은 site 여러 페이지는 이 칸 수의 표로 묶어 보여 준다
PAGE_GRID_IMAGE_WIDTH: int = 260        # 그 표 안 아래 영역 이미지 폭 (px)
PAGE_COMPARE_MIN: int = 3               # 한 페이지에서 바뀐 영역이 이만큼 이상이면 전체 페이지 AS-WAS / AS-IS 한 장으로 보여 준다 (0 이면 안 씀)
PAGE_COMPARE_COL_WIDTH: int = 400       # 그 이미지에서 한쪽 페이지의 폭 (px)
PAGE_COMPARE_MINI_WIDTH: int = 100       # 그 오른쪽에 붙는, 페이지 전체 길이를 보는 작은 그림의 한쪽 폭 (0 이면 안 넣음)
PAGE_COMPARE_FONT: str = r"C:\Windows\Fonts\malgunbd.ttf"   # 이미지 안 한글 표시용. 없으면 번호만 적는다
COPY_CHANGE_LOG: bool = True            # 제목, 첫 배너의 문구가 바뀐 시점을 기록에 남긴다 (이것만으로는 메일을 보내지 않는다)
COMPARE_IMAGE_WIDTH: int = 420          # 메일 본문 비교 이미지 폭 (px)
SPOT_ABOVE_PX: int = 450                # 영역이 없어진 자리를 보여 줄 때 위, 아래로 담을 높이 (px)
SPOT_BELOW_PX: int = 550
AREA_IMAGE_WIDTH: int = 330             # 내용 교체, 커짐: 영역 전체를 줄여 보여 줄 폭 (px)
AREA_BELOW_PX: int = 360                # 영역 끝 아래로 더 보여 줄 높이 (px). 아래 영역이 올라오고 내려간 것을 보이려는 것
COMPARE_MAX_GONE_SHOTS: int = 3         # 사라짐 1건당 보여줄 기준 캡처 수

# ─── 클릭 태깅 (link name, 콜 값) ─────────────────────────────────
CAPTURE_PY: Path | None = None          # 예: Path(__file__).resolve().parent / "page_capture_changed.py"
                                        # 바뀐 페이지를 바로 저장할 페이지 캡처 스크립트. '--only-urls URL …' 을 받아야 한다. None 이면 안 띄운다
CAPTURE_SKIP_KINDS: list[str] = ["열기 실패"]     # 이 상태만 있는 페이지는 캡처하지 않는다

CLICK_INFO: bool = True                 # 사라진 / 비어 버린 컴포넌트의 클릭 요소 정보를 메일에 적는다
CLICK_MAX_PER_COMP: int = 80            # 컴포넌트마다 기준에 남길 클릭 요소 수
CLICK_MAX_IN_MAIL: int = 15             # 메일 1건에 적을 클릭 요소 수 (넘으면 '외 N개')
SLOT_MEASURE_MAX: int = 30              # 한 페이지에서 한 번에 잴 새 태깅 종류 수 (나머지는 다음 실행 때)
SLOT_CALL_WAIT_MS: int = 2_500          # 콜 1개를 기다리는 상한
TAG_SCRIPT_RE: str = r"//assets\.adobedtm\.com/"      # 버튼을 누를 때 받아 오는 Adobe 태그 스크립트
SLOT_REAL_CLICK_MAX: int = 8            # 직접 눌러 볼 버튼 수 (임시 링크로 콜이 안 나는 태깅)
SLOT_METHOD: int = 2                    # 재는 방법을 바꾸면 올린다. 이전 방법으로 못 잰 태깅을 다시 잰다
SLOT_MAX_TRIES: int = 2                 # 콜이 안 나오는 태깅은 이만큼 재고 그만둔다
# 수집 콜 URL (AEP Web SDK, 옛 AppMeasurement)
BEACON_URL_RE: str = r"/ee/.*/(collect|interact)|/b/ss/"
# 재는 동안 막을 다른 추적 요청 (전부 막으면 AA 콜도 안 나온다)
TRACKER_URL_RE: str = r"/g/collect|event-tracking|doubleclick|google-analytics|analytics\.|/pixel|snapchat|facebook|fwpixel"
# 값 위치에서 뺄 변수 (페이지 이름, URL 이라 라벨과 겹쳐 보일 뿐이다)
SLOT_SKIP_VARS: list[str] = ["v40", "v92", "v96"]
# 임시 링크로는 콜이 안 나와 실제 요소를 마우스로 눌러 재는 an-ca (페이지 안 이동 href="#…" 인 것만 누른다)
SLOT_REAL_CLICK_CA: list[str] = ["navigation"]

# ─── 브라우저 ──────────────────────────────────────────────────────
MAX_WORKERS: int = 3
BROWSER_HEADLESS: bool = True
BROWSER_CHANNEL: str | None = "chrome"  # None 이면 Playwright 번들 Chromium
BROWSER_TIMEOUT_MS: int = 60_000
BROWSER_LOCALE: str = "en-US"
BROWSER_USER_AGENT: str | None = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/135.0.0.0 Safari/537.36"
)
BROWSER_VIEWPORT: dict = {"width": 1440, "height": 900}
SCROLL_STEPS: int = 40                  # 끝까지 스크롤하며 레이지 로딩을 띄운다
SCROLL_STEP_PX: int = 1200
SCROLL_WAIT_MS: int = 250
SETTLE_MS: int = 2_000
COOKIE_CONSENT_SELECTORS: list[str] = ["#truste-consent-button", ".cookie-bar [an-ac='cookie bar:accept']"]
COOKIE_WAIT_MS: int = 8_000             # 쿠키 창이 늦게 뜨는 site(fr 등)를 위해 이만큼 기다린다. 안 뜨는 site 는 이만큼 더 걸린다
# 닫기에 실패해도 캡처에 안 찍히도록 캡처 직전에 숨길 쿠키 창 요소
COOKIE_HIDE_CSS: str = ("#consent_blackbar, #truste-consent-track, .truste_overlay, .truste_box_overlay, "
                        ".truste-consent-content, .cookie-bar { display: none !important; }")

# ─── 출력 ──────────────────────────────────────────────────────────
SCRIPT_DIR = Path(__file__).resolve().parent
OUTPUT_DIR: Path = SCRIPT_DIR / "output"
BASELINE_JSON: str = "_baseline.json"
ALERT_STATE_JSON: str = "_alert_state.json"
HISTORY_CSV: str = "_history.csv"
NOTICES_JSON: str = "_notices.json"      # 다음 알림 메일에 한 번 적을 정정 내용 {"notices": [{"text", "drop_events": [{"start", "url"}]}]}
EVENTS_JSON: str = "_events.json"        # 누적 HTML 의 원본 (건별 시작, 끝, 내용, 이미지)
CAPTURE_LOG: str = "_page_capture_launch.log"   # 페이지 캡처를 띄운 기록
TAG_SLOTS_JSON: str = "_tag_slots.json"  # 태깅 종류별 콜 값 위치 실측
RUN_LOG: str = "_run_latest.log"
SHOT_SUBDIR: str = "shots"
BASELINE_SHOT_SUBDIR: str = "baseline_shots"
LAST_PAGE_SUBDIR: str = "last_pages"     # 페이지마다 마지막 실행의 전체 캡처와 영역 좌표 1벌 (다음 실행의 AS-WAS)
HISTORY_SUBDIR: str = "history"          # 메일에 붙인 기록 HTML 을 버전별로 남기는 폴더

# ─── Outlook 연결 ──────────────────────────────────────────────────
# 새 Outlook(olk.exe)은 COM 을 지원하지 않아 창 없는 클래식 OUTLOOK.EXE(-Embedding)를 띄워 쓴다.
# 이게 멈추면 Dispatch 가 끝없이 기다리므로 별도 프로세스로 먼저 응답을 확인하고,
# 시간 안에 답이 없으면 창 없는 OUTLOOK.EXE 만 종료 후 재시도한다. 클래식 Outlook 만 쓰는 PC 에서도 그대로 동작한다.
OUTLOOK_PROBE_TIMEOUT_SEC = 180
OUTLOOK_RESTART_WAIT_SEC = 15

# ════════════════════════════════════════════════════════════════════
# 내부 사용
# ════════════════════════════════════════════════════════════════════
logger = logging.getLogger("who_moved_my_banner")
_OL_MAIL_ITEM = 0
_OL_FOLDER_INBOX = 6
_MAIL_MOVE_SCAN_LIMIT = 200     # 받은편지함에서 최근 몇 통까지 볼지
_MAIL_MOVE_POLL_SEC = 5
_MAPI_ATTACH_CONTENT_ID = "http://schemas.microsoft.com/mapi/proptag/0x3712001F"
_CAPTURE_STEP = 3000            # 전체 캡처를 나눠 찍는 높이. 한 번에 찍으면 16,384px 넘는 페이지에서 멈추거나 같은 그림이 반복된다
_PAGE_COMPARE_GAP, _PAGE_COMPARE_MINI_GAP = 24, 8
_TITLE_BLEED = 20
_PAGE_COMPARE_SLICE = 1500      # 이보다 긴 이미지는 Outlook 이 잘라 보여 줘서 나눠 넣는다
_MARK_COLORS = {"사라짐": "#C0504D", "비어 있음": "#D9822B", "작아짐": "#D9822B", "새로 생김": "#2E8B57", "커짐": "#2F6DB5",
                "교체": "#7A5BA6", "문구 바뀜": "#0B7A75"}
_COMP_ATTR = "data-wmmb-i"      # 컴포넌트 캡처용으로 요소에 붙이는 순번 속성

# 순번 속성이 붙은 컴포넌트의 페이지 좌표. 반환: {x, y, w, h} 또는 null
_RECT_JS = r"""
(sel) => {
  const el = document.querySelector(sel);
  if (!el) return null;
  const r = el.getBoundingClientRect();
  return {x: Math.max(0, r.left + window.scrollX), y: Math.max(0, r.top + window.scrollY),
          w: Math.round(r.width), h: Math.round(r.height)};
}
"""

# 스크롤을 따라다니는 요소가 조각마다 찍히지 않게 한다
_UNSTICK_JS = r"""
() => { for (const el of document.querySelectorAll('body *')) {
  const p = getComputedStyle(el).position;
  if (p === 'fixed') el.style.setProperty('opacity', '0', 'important');
  else if (p === 'sticky') el.style.setProperty('position', 'relative', 'important');
} }
"""

_IMAGES_READY_JS = """() => [...document.querySelectorAll('#content img, #container img, main img')].every(m => {
  const r = m.getBoundingClientRect();
  return !m.offsetParent || r.right <= 0 || r.left >= innerWidth || (m.complete && m.naturalWidth); })"""

# 본문 컴포넌트 목록을 뽑는 JS. 반환: [{type, h, imgs, links, text}]
_COMPONENTS_JS = r"""
(cfg) => {
  const waiting = m => { const r = m.getBoundingClientRect();     // 화면 폭 안에 보이는데 아직 안 뜬 이미지
    return m.offsetParent && r.right > 0 && r.left < innerWidth && !(m.complete && m.naturalWidth); };
  const H = el => el.getBoundingClientRect().height;
  const SKIP_TAG = ['SCRIPT','STYLE','NOSCRIPT','HEADER','FOOTER','NAV','IFRAME'];
  const SKIP_RE = /(^|[\s_-])(gnb|footer|header|breadcrumb|cookie|truste|chatbot|floating|fab)([\s_-]|$)/i;
  const ignore = new Set(cfg.ignore);
  const typeOf = el => {
    const c = (el.className || '').toString().trim().split(/\s+/)[0];
    return c || (el.id ? '#' + el.id : el.tagName.toLowerCase());
  };
  const vis = el => [...el.children].filter(c => H(c) >= cfg.minH && !SKIP_TAG.includes(c.tagName)
      && !SKIP_RE.test(((c.className || '').toString()) + ' ' + (c.id || '')));
  let root = document.querySelector('#content') || document.querySelector('#container')
          || document.querySelector('main') || document.body;
  for (let i = 0; i < 30; i++) {
    const v = vis(root);
    if (v.length >= 3 || !v.length) break;
    root = v.sort((a, b) => H(b) - H(a))[0];
  }
  const WRAP_RE = /(wrap|responsivegrid|aem-Grid$)/i;
  let items = [];
  for (const el of vis(root)) {
    const t = typeOf(el);
    const inner = vis(el);
    if (WRAP_RE.test(t) && !/^[a-z]{2}-g-/.test(t) && inner.length >= 2) items.push(...inner);
    else items.push(el);
  }
  items = items.filter(el => !ignore.has(typeOf(el)));
  items.forEach((el, i) => el.setAttribute(cfg.attr, String(i)));
  return items.map(el => ({
    type: typeOf(el), h: Math.round(H(el)),
    imgs: el.querySelectorAll('img, picture, video').length,
    links: el.querySelectorAll('a, button').length,
    text: (el.innerText || '').trim().replace(/\s+/g, ' ').slice(0, 80),
    long: (el.innerText || '').trim().replace(/\s+/g, ' ').slice(0, 300),
    head: (el.innerText || '').trim().split('\n')[0].trim().replace(/\s+/g, ' ').slice(0, 80),
    img: (() => { const m = el.querySelector('img');
                  const s = m ? (m.currentSrc || m.src || '') : '';
                  return s.split('?')[0].split('/').pop().slice(0, 80); })(),
    wait: [...el.querySelectorAll('img')].filter(waiting).length,
    clicks: (() => {
      const out = [], seen = new Set();
      for (const e of el.querySelectorAll('a, button')) {
        const g = k => (e.getAttribute(k) || '').trim();
        const t = g('an-tr') ? {tr: g('an-tr'), ca: g('an-ca'), ac: g('an-ac'), la: g('an-la')}
                : g('data-omni') ? {tr: g('data-omni-type'), ca: '', ac: '', la: g('data-omni'), omni: 1,
                   ga: ['ga-ca', 'ga-ac', 'ga-la'].map(g)}
                : {tr: '', ca: '', ac: '', la: ''};
        if (e.tagName === 'A' && g('href')) t.link = 1;
        t.text = ((e.innerText || '').trim() || g('aria-label') || g('title')).replace(/\s+/g, ' ').slice(0, 60);
        const k = [t.tr, t.ca, t.ac, t.la, t.tr ? '' : t.text].join('|');
        if ((!t.la && !t.text) || seen.has(k)) continue;
        seen.add(k); out.push(t);
        if (out.length >= cfg.maxClicks) break;
      }
      return out;
    })(),
  }));
}
"""


# ─── 대상 URL ──────────────────────────────────────────────────────

def load_targets(sites_filter: list[str] | None) -> list[tuple[str, str]]:
    rows: list[tuple[str, str]] = []
    if URL_XLSX:
        import openpyxl
        wb = openpyxl.load_workbook(URL_XLSX, read_only=True, data_only=True)
        try:
            ws = wb[URL_SHEET]
            for r in ws.iter_rows(min_row=URL_FIRST_ROW, values_only=True):
                year = r[URL_COL_YEAR - 1] if len(r) >= URL_COL_YEAR else None
                site = r[URL_COL_SITE - 1] if len(r) >= URL_COL_SITE else None
                url = r[URL_COL_URL - 1] if len(r) >= URL_COL_URL else None
                if not site or not url or str(year).strip() == URL_YEAR_SKIP:
                    continue
                rows.append((str(site).strip().lower(), str(url).strip()))
        finally:
            wb.close()
    # EXTRA_URLS 는 TARGET_SITES 밖 site 라도 본다 (--sites 를 줬을 때만 그 site 로 거른다)
    rows = [(s, u, False) for s, u in rows] + [(s.lower(), u, True) for s, u in EXTRA_URLS]
    want = [s.lower() for s in (sites_filter or TARGET_SITES)]
    seen, out = set(), []
    for site, url, extra in rows:
        if want and site not in want and not (extra and not sites_filter):
            continue
        if not url.lower().startswith("http") or any(x in url for x in EXCLUDE_URLS):
            continue
        key = url.lower().rstrip("/")
        if key in seen:
            continue
        seen.add(key)
        out.append((site, url))
    return out


# ─── 페이지 관찰 ───────────────────────────────────────────────────

def _url_key(url: str) -> str:
    import hashlib
    return hashlib.md5(url.lower().rstrip("/").encode("utf-8")).hexdigest()[:10]


def _capture_page(page, comps: list[dict], path: Path) -> None:
    """전체 페이지를 _CAPTURE_STEP 씩 스크롤하며 찍어 한 장으로 붙이고, 컴포넌트마다 그 안의 위치를 c['rect'] 에 넣는다."""
    import io
    from PIL import Image
    w = BROWSER_VIEWPORT["width"]
    page.set_viewport_size({"width": w, "height": _CAPTURE_STEP})
    page.evaluate("scrollTo(0, 0)")
    page.wait_for_timeout(500)
    height = page.evaluate("Math.ceil(document.documentElement.scrollHeight)")
    sheet = Image.new("RGB", (w, height), "white")
    for y in range(0, height, _CAPTURE_STEP):
        page.evaluate(f"scrollTo(0, {y})")
        page.wait_for_timeout(200)
        page.evaluate(_UNSTICK_JS)
        top = round(page.evaluate("window.scrollY"))
        sheet.paste(Image.open(io.BytesIO(page.screenshot(type="jpeg", quality=90, timeout=CAPTURE_TIMEOUT_MS))), (0, top))
    for i, c in enumerate(comps):
        c["rect"] = page.evaluate(_RECT_JS, f'[{_COMP_ATTR}="{i}"]')
    path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(path, quality=SHOT_JPEG_QUALITY)


def _crop(sheet, c: dict, max_h: int):
    r = c.get("rect")
    if not r or r["w"] < 1 or r["h"] < 1 or r["y"] >= sheet.height:
        return None
    x, y = round(r["x"]), round(r["y"])
    return sheet.crop((x, y, min(x + r["w"], sheet.width), min(y + min(r["h"], max_h), sheet.height)))


def _capture_components(sheet_path: Path, comps: list[dict], comp_dir: Path, prefix: str) -> None:
    """전체 캡처에서 컴포넌트마다 잘라 c['shot'] 에 OUTPUT_DIR 기준 상대경로를 넣는다. 실패하면 빈 문자열 (다시 시도하지 않는다)."""
    from PIL import Image
    comp_dir.mkdir(parents=True, exist_ok=True)
    with Image.open(sheet_path) as sheet:
        for i, c in enumerate(comps):
            c["shot"] = ""
            im = _crop(sheet, c, COMP_SHOT_MAX_HEIGHT)
            if im is None or not im.width or not im.height:
                continue
            p = comp_dir / f"{prefix}_{i:02d}_{re.sub(r'[^A-Za-z0-9_-]', '', c['type'])[:40]}.jpg"
            im.save(p, quality=SHOT_JPEG_QUALITY)
            c["shot"] = p.relative_to(OUTPUT_DIR).as_posix()


def _grew(b: dict, n: dict) -> bool:
    """커짐인가. 이미지가 덜 떴을 때 잰 높이와는 비교하지 않는다 (작게 재어져 커진 것처럼 보인다)."""
    return (b.get("wait") == 0 and n["h"] - b["h"] >= GROW_MIN_PX and n["h"] >= b["h"] * GROW_MIN_RATIO)


def _accept_cookies(page, wait_ms: int) -> bool:
    """쿠키 동의 버튼을 누른다. wait_ms > 0 이면 버튼이 뜰 때까지 그만큼 기다린다 (fr 은 로드 뒤 늦게 뜬다)."""
    if not COOKIE_CONSENT_SELECTORS:
        return False
    loc = page.locator(", ".join(COOKIE_CONSENT_SELECTORS)).first
    try:
        if wait_ms > 0:
            loc.wait_for(state="visible", timeout=wait_ms)
        elif not loc.is_visible():
            return False
        loc.click(timeout=3_000)
        page.wait_for_timeout(500)
        return True
    except Exception:
        return False


# 태깅 속성만 옮긴 임시 링크를 눌러 콜을 낸다. class, href 를 안 옮기므로 버튼 본래 동작은 일어나지 않는다
_CLICK_TAG_JS = r"""
(t) => {
  const a = document.createElement('a');
  const set = t.omni ? {'data-omni-type': t.tr, 'data-omni': t.la,
    ...(t.ga && t.ga.some(x => x) ? {'ga-ca': t.ga[0], 'ga-ac': t.ga[1], 'ga-la': t.ga[2]} : {})} : {'an-tr': t.tr, 'an-ca': t.ca, 'an-ac': t.ac, 'an-la': t.la};
  for (const [k, v] of Object.entries(set)) a.setAttribute(k, v);
  a.addEventListener('click', e => e.preventDefault());     // href 를 주면 이동 처리로 evaluate 가 끝나지 않는다
  a.textContent = t.text || 'link';
  a.style.cssText = 'position:fixed;left:0;top:0;z-index:2147483647';
  document.body.appendChild(a);
  a.click();
  setTimeout(() => a.remove(), 1500);
}
"""


# 페이지 안 이동(#) 링크 중 화면에 보이는 그 요소
_FIND_REAL_JS = r"""
(t) => [...document.querySelectorAll('a[an-tr][href^="#"]')].find(x =>
  x.getAttribute('an-tr') === t.tr && x.getAttribute('an-la') === t.la && x.offsetWidth > 0) || null
"""


def _slot_key(site: str, t: dict) -> str:
    return "|".join([site, t["tr"], t["ca"], re.sub(r"\d+$", "", t["ac"])])     # product list1, 2 … 는 한 종류


def _norm(v: str) -> str:
    return re.sub(r"[\W_]+", " ", str(v).lower()).strip()


def _parse_beacon(body: str, url: str) -> list[tuple[str, dict[str, str], list[str]]]:
    """수집 콜 → [(link name, {변수: 값}, [이벤트])]. 변수 이름은 v26, p11 처럼 줄인다."""
    out = []
    try:
        events = json.loads(body).get("events") or []
    except Exception:
        from urllib.parse import parse_qsl, urlsplit
        q = dict(parse_qsl(urlsplit(url).query) + parse_qsl(body))
        if q.get("pev2"):
            var = {("p" + k[1:] if k[0] == "c" else k): v for k, v in q.items() if re.fullmatch(r"[vc]\d+", k)}
            out.append((q["pev2"], var, [e.split("=")[0].replace("event", "e") for e in q.get("events", "").split(",") if e]))
        return out
    for ev in events:
        x = ev.get("xdm") or {}
        name = ((x.get("web") or {}).get("webInteraction") or {}).get("name") or ""
        an = (x.get("_experience") or {}).get("analytics") or {}
        cd = an.get("customDimensions") or {}
        var = {p + k[len(g) - 1:]: str(v) for g, p in (("eVars", "v"), ("props", "p"))
               for k, v in (cd.get(g) or {}).items() if v not in (None, "")}
        evs = [k.replace("event", "e") for k in an.get("event1to100") or {}]     # 101 이상은 페이지 속도 등
        if name:
            out.append((name, var, evs))
    return out


def _real_click(ctx, page, labels: list[str], calls: list, rx, found):
    """임시 링크로는 콜이 안 나는 site(버튼마다 클릭 처리가 붙어 있음)는 화면에 보이는 그 버튼을 직접 누른다.
    누르는 동안에는 태그 스크립트만 빼고 모든 요청을 막으므로 수집, 장바구니 담기, 이동이 실제로 일어나지 않는다."""
    def stop(route):
        if rx.search(route.request.url):
            calls.extend(_parse_beacon(route.request.post_data or "", route.request.url))
        if route.request.method == "GET" and re.search(TAG_SCRIPT_RE, route.request.url):
            route.continue_()               # 콜을 만드는 태그 스크립트는 누를 때 받아 온다. 막으면 콜이 안 난다
        else:
            route.abort("aborted")

    ctx.route("**/*", stop)
    try:
        for la in labels:
            el = next((e for e in page.query_selector_all(f"[data-omni={json.dumps(la)}]") if e.is_visible()), None)
            if el is None:
                continue
            calls.clear()
            try:
                el.evaluate("e => e.scrollIntoView({block: 'center', behavior: 'instant'})")   # 위에 고정된 메뉴에 가려지지 않게
                page.wait_for_timeout(300)
                el.click(timeout=SLOT_CALL_WAIT_MS)
            except Exception:
                continue                    # 다른 것에 가려진 버튼. 다음 버튼으로
            for _ in range(SLOT_CALL_WAIT_MS // 100):
                page.wait_for_timeout(100)
                hit = found(la)
                if hit:
                    return la, hit
    except Exception as e:                  # 페이지가 바뀌면 못 잰 것으로 둔다
        logger.info("직접 눌러 재기 실패: %s", (str(e).splitlines() or [""])[0][:120])
    finally:
        ctx.unroute("**/*", stop)
    return None


def _measure_slots(ctx, page, comps: list[dict], site: str, slots: dict) -> None:
    """처음 보는 태깅 종류마다 콜을 한 번 내 보고, 라벨(an-la)이 어느 변수로 가는지 slots 에 적는다."""
    todo: dict[str, dict] = {}
    for c in comps:
        for t in c.get("clicks") or []:
            k = _slot_key(site, t)
            old = slots.get(k)
            if t["la"] and k not in todo and (old is None or ("name" not in old and (old.get("method") != SLOT_METHOD or old.get("tries", 0) < SLOT_MAX_TRIES))):
                todo[k] = t
    if not todo:
        return
    calls: list[tuple[str, dict, list]] = []
    rx = re.compile(BEACON_URL_RE)

    def same(v: str, want: str) -> bool:
        """콜 값이 라벨과 같거나, 한쪽이 다른 쪽을 포함한다 (상품 클릭은 뒤에 위치 등이 더 붙는다)."""
        v = _norm(v)
        return v == want or (min(len(v), len(want)) >= 12 and (want in v or v in want))

    def block(route):
        req = route.request
        try:
            if rx.search(req.url):
                calls.extend(_parse_beacon(req.post_data or "", req.url))
        finally:
            route.abort()

    ctx.route(re.compile(f"{BEACON_URL_RE}|{TRACKER_URL_RE}"), block)
    page.wait_for_timeout(1_500)            # 그전에 쌓인 콜(스크롤 등)을 흘려보낸다
    for k, t in list(todo.items())[:SLOT_MEASURE_MAX]:
        calls.clear()
        if t["ca"] in SLOT_REAL_CLICK_CA:
            el = page.evaluate_handle(_FIND_REAL_JS, t).as_element()
            try:
                if el:
                    el.click(timeout=SLOT_CALL_WAIT_MS)
            except Exception:
                pass                        # 가려져 못 누르면 못 잰 것으로 둔다
        else:
            page.evaluate(_CLICK_TAG_JS, t)
        def found(la: str):
            w = _norm(la)
            return next((c for c in calls if w in _norm(c[0]) or any(same(v, w) for v in c[1].values())), None)

        hit = None
        for _ in range(SLOT_CALL_WAIT_MS // 100):
            page.wait_for_timeout(100)
            hit = found(t["la"])
            if hit:
                break
        if not hit and t.get("omni"):
            labels = [x["la"] for c in comps for x in c.get("clicks") or [] if x["la"] and _slot_key(site, x) == k]
            got = _real_click(ctx, page, list(dict.fromkeys(labels))[:SLOT_REAL_CLICK_MAX], calls, rx, found)
            if got:
                t, hit = {**t, "la": got[0]}, got[1]
        want = _norm(t["la"])
        if not hit:
            old = slots.get(k) or {}
            slots[k] = {"tries": (old.get("tries", 0) if old.get("method") == SLOT_METHOD else 0) + 1, "method": SLOT_METHOD}
            continue
        name, var, evs = hit
        slots[k] = {"name": name, "la": t["la"], "ac": t["ac"],
                    "vars": {v: x for v, x in var.items() if v not in SLOT_SKIP_VARS and same(x, want)},
                    "events": evs, "at": f"{datetime.now():%Y-%m-%d}"}
    ctx.unroute_all(behavior="ignoreErrors")
    logger.info("🔎 콜 값 재기 %s: 새 태깅 %d종 중 %d종 확인", site, len(todo), sum("name" in slots.get(k, {}) for k in todo))


def _call_info(site: str, t: dict, slots: dict) -> tuple[str, str, str]:
    """클릭 요소 → (link name, 콜 값, 비고). 이 site 에서 못 쟀으면 같은 태깅을 잰 다른 site 것을 쓴다."""
    base = "|".join(x for x in (t["tr"], t["ca"], t["ac"], t["la"]) if x)
    if not base:
        return "", "", "태깅 속성 없음"
    if t.get("ga") and any(t["ga"]):
        base += "|" + "|".join(t["ga"])
    s, note = slots.get(_slot_key(site, t)) or {}, ""
    if "name" not in s:
        tail = _slot_key("", t)
        k = next((k for k, v in slots.items() if "name" in v and k[k.index("|"):] == tail), None)
        if not k:
            return base, "", "콜 값 미확인"
        s, note = slots[k], f"콜 값은 {k.split('|')[0]} 에서 같은 태깅으로 확인"
    # 잰 link name 뒤에 붙는 'e26,|v1,v2,…,v26,' 꼬리는 태깅 종류가 같으면 같다
    m = re.search(r"\|((?:(?:e\d+|sc\w+),)*\|(?:(?:[vp]\d+|products),)+)\s*$", s["name"])
    evs = (re.findall(r"sc\w+", m.group(1).split("|")[0]) if m else []) + s["events"]     # 장바구니 담기 등은 scAdd 로 나간다
    # 라벨이 link name 에 안 들어가는 태깅(data-omni)은 잰 link name 그대로
    name = base + ("|" + m.group(1) if m else "") if _norm(s["la"]) in _norm(s["name"]) else s["name"]
    # 상품 클릭은 라벨 앞에 'product list1:' 같은 말이 붙으므로, 잰 값에서 라벨과 an-ac 만 바꿔 쓴다
    def fill(x: str) -> str:
        if s["la"] not in x:
            # 'a|b' 라벨을 변수마다 나눠 보내는 site (예: 변수 하나에 a, 다른 변수에 b). 잰 값과 같은 자리의 조각을 쓴다
            was, now = s["la"].split("|"), t["la"].split("|")
            for i in range(len(was)):
                for j in range(i + 1, len(was) + 1):
                    if _norm("|".join(was[i:j])) == _norm(x):
                        return "|".join(now[i:j] if j < len(was) else now[i:])
            return t["la"]
        x = x.replace(s["la"], t["la"])
        return x.replace(s["ac"], t["ac"]) if s["ac"] else x
    val = "\n".join(f"{v} = {fill(x)}" for v, x in s["vars"].items()) or "라벨이 들어간 변수 없음"
    return name, val + (f"\n이벤트 {', '.join(evs)}" if evs else ""), note


class PageMoved(Exception):
    """열린 URL 이 기대한 URL 과 다르다 (리다이렉트). 문구 = 넘어간 URL."""


def _same_page(expected: str, final: str) -> bool:
    """host(www 제외)와 경로가 같고, 원래 URL 의 쿼리(?category=tv 등)가 남아 있으면 같은 페이지."""
    from urllib.parse import parse_qsl, urlsplit
    a, b = urlsplit(expected.lower()), urlsplit(final.lower())
    return (a.netloc.removeprefix("www.") == b.netloc.removeprefix("www.") and a.path.rstrip("/") == b.path.rstrip("/")
            and set(parse_qsl(a.query)) <= set(parse_qsl(b.query)))


def _open_and_read(browser, url: str, shot: Path | None = None,
                   comp_dir: Path | None = None, comp_prefix: str = "",
                   site: str = "", slots: dict | None = None, expect: str = "", seen: dict | None = None) -> list[dict]:
    """expect 를 주면 다른 URL 로 넘어갔을 때 PageMoved 를 낸다. seen 에는 실제로 열린 URL 을 적는다."""
    kwargs = {"locale": BROWSER_LOCALE, "viewport": BROWSER_VIEWPORT}
    if BROWSER_USER_AGENT:
        kwargs["user_agent"] = BROWSER_USER_AGENT
    ctx = browser.new_context(**kwargs)
    ctx.set_default_timeout(BROWSER_TIMEOUT_MS)
    try:
        page = ctx.new_page()
        resp = page.goto(url, wait_until="load")
        if resp is not None and resp.status >= 400:
            raise RuntimeError(f"HTTP {resp.status}")
        if expect and not _same_page(expect, page.url):
            raise PageMoved(page.url)
        _accept_cookies(page, COOKIE_WAIT_MS)
        for _ in range(SCROLL_STEPS):
            page.mouse.wheel(0, SCROLL_STEP_PX)
            page.wait_for_timeout(SCROLL_WAIT_MS)
        page.wait_for_timeout(SETTLE_MS)
        if expect and not _same_page(expect, page.url):     # 스크립트로 늦게 넘어간 경우
            raise PageMoved(page.url)
        if seen is not None:
            seen["final"] = page.url
        _accept_cookies(page, 0)        # 스크롤 중에 뒤늦게 뜬 경우
        if COOKIE_HIDE_CSS:
            try:
                page.add_style_tag(content=COOKIE_HIDE_CSS)
            except Exception:
                pass
        try:
            page.wait_for_function(_IMAGES_READY_JS, timeout=IMAGE_WAIT_MS)
        except Exception:
            pass                        # 덜 뜬 채로 재면 컴포넌트의 wait 에 남는다
        comps = page.evaluate(_COMPONENTS_JS, {"ignore": IGNORE_TYPES, "minH": MIN_COMPONENT_HEIGHT,
                                               "attr": _COMP_ATTR, "maxClicks": CLICK_MAX_PER_COMP})
        if comps and shot is not None:
            try:
                _capture_page(page, comps, shot)
                if comp_dir is not None and COMP_SHOTS:
                    _capture_components(shot, comps, comp_dir, comp_prefix)
            except Exception as e:          # 캡처가 안 돼도 컴포넌트 비교는 한다
                logger.warning("⚠️ 캡처 실패 %s: %s", url, str(e).splitlines()[0][:150])
            page.set_viewport_size(BROWSER_VIEWPORT)
        if CLICK_INFO and slots is not None:
            try:                        # 맨 마지막에 한다 (이 뒤로는 추적 요청이 막힌다)
                _measure_slots(ctx, page, comps, site, slots)
            except Exception as e:
                logger.warning("⚠️ 콜 값 재기 실패 %s: %s", url, str(e).splitlines()[0][:150])
        return comps
    finally:
        ctx.close()


def compare(base: list[dict], now: list[dict]) -> list[dict]:
    """기준과 지금을 비교해 문제 목록을 만든다. 문제 = {kind, type, n, detail}"""
    issues: list[dict] = []
    if not now:
        return [{"kind": "열기 실패", "type": "-", "n": 0, "detail": "컴포넌트를 하나도 못 찾음"}]
    base = _align_types(base, now)
    by_b: dict[str, list[dict]] = {}
    by_n: dict[str, list[dict]] = {}
    for c in base:
        by_b.setdefault(c["type"], []).append(c)
    for c in now:
        by_n.setdefault(c["type"], []).append(c)
    if len(now) < len(base) * MOSTLY_GONE_RATIO:
        issues.append({"kind": "대부분 사라짐", "type": "-", "n": len(base) - len(now),
                       "detail": f"기준 {len(base)}개 중 {len(now)}개만 보임 (로드 실패일 수도 있음)"})
    matched = {t: _match(bl, by_n.get(t, [])) for t, bl in by_b.items()}
    alive = {id(b): n for m in matched.values() for b, n, _ in m[0]}
    swaps = _swaps(base, now)
    out_b, in_n = {id(b) for b, _ in swaps}, {id(n) for _, n in swaps}
    added = any(id(n) not in in_n for t, nl in by_n.items() for n in (matched[t][2] if t in matched else nl))

    def spot(g: dict) -> float | None:
        """g 가 있던 자리의 지금 y 좌표: 바로 위 영역의 끝, 없으면 바로 아래 영역의 시작."""
        i = next(k for k, x in enumerate(base) if x is g)
        up = next((alive[id(x)] for x in reversed(base[:i]) if id(x) in alive), None)
        down = next((alive[id(x)] for x in base[i + 1:] if id(x) in alive), None)
        if up and up.get("rect"):
            return up["rect"]["y"] + up["rect"]["h"]
        return down["rect"]["y"] if down and down.get("rect") else None

    for b, n in swaps:
        k, lost = len(n.get("clicks") or []), len(_lost_clicks(b, n) or [])
        issues.append({"kind": "교체", "type": b["type"], "n": 1 + next(j for j, x in enumerate(base) if x is b),
                       "detail": f"'{_name(b)}' → '{_name(n)}'. 높이 {b['h']:,} → {n['h']:,}px. "
                                 + (f"기존 클릭 요소 {lost}개 없어짐 (클릭 데이터 끊김)" if lost else "끊기는 클릭 요소 없음")
                                 + (f", 지금 클릭 요소 {k}개" if k else ""),
                       "sig": _sig(n), "clicks": _lost_clicks(b, n), "_was": [b], "_now": n,
                       "shift": _merge_shifts([_shift_info(base, b, b["h"] - n["h"], alive, added)]),
                       "base_shots": [b["shot"]] if b.get("shot") else [], "now_shot": n.get("shot") or ""})
    for t, bl in by_b.items():
        nl = by_n.get(t, [])
        pairs, gone, _ = matched[t]
        gone = [g for g in gone if id(g) not in out_b]
        if gone:
            issues.append({"kind": "사라짐", "type": t, "n": len(gone), "_was": gone, "_spot": [spot(g) for g in gone],
                           "detail": f"{len(bl)}개 → {len(nl)}개. 사라진 것: "
                                     + " / ".join(_label(g)[:50] for g in gone[:3]),
                           "sig": " / ".join(_sig(g) for g in gone),
                           "lost_links": sum(g["links"] for g in gone),
                           "shift": _merge_shifts([_shift_info(base, g, g["h"], alive, added) for g in gone]),
                           "clicks": [t for g in gone for t in g["clicks"]] if all("clicks" in g for g in gone) else None,
                           "base_shots": [g["shot"] for g in gone[:COMPARE_MAX_GONE_SHOTS] if g.get("shot")],
                           "now_shot": ""})
        for b, n, i in pairs:
            if _went_empty(b, n):
                empty_items = (b["imgs"] + b["links"]) > 0 and (n["imgs"] + n["links"]) == 0
                why = "이미지, 링크 0개" if empty_items else f"높이 {b['h']} → {n['h']}px"
                issues.append({"kind": "비어 있음", "type": t, "n": i, "_was": [b],
                               "detail": f"{i}번째, {why}. 기준 때 내용: {_label(b)[:60]}",
                               "sig": _sig(b),
                               "lost_links": max(b["links"] - n["links"], 0),
                               "shift": _merge_shifts([_shift_info(base, b, b["h"] - n["h"], alive, added)]),
                               "clicks": _lost_clicks(b, n),
                               "base_shots": [b["shot"]] if b.get("shot") else [],
                               "now_shot": n.get("shot") or ""})
    if GROW_ALERT:
        paired = {id(n): b for m in matched.values() for b, n, _ in m[0]}
        lost = any(m[1] for m in matched.values())
        for t, nl in by_n.items():
            pairs, _, fresh = matched.get(t, ([], [], nl))
            fresh = [n for n in fresh if id(n) not in in_n]
            if len(nl) < len(by_b.get(t, [])):
                continue                        # 줄어든 종류는 기준이 안 바뀌어 매번 다시 나온다
            for n in fresh:
                k = len(n.get("clicks") or []) or n["links"]
                issues.append({"kind": "새로 생김", "type": t, "n": 1 + next(j for j, x in enumerate(nl) if x is n),
                               "detail": f"{len(by_b.get(t, []))}개 → {len(nl)}개. 새로 생긴 것: {_label(n)[:60]}. "
                                         + (f"클릭 요소 {k}개" if k else "클릭 요소 아님 (링크, 버튼 없음)"),
                               "sig": _sig(n), "shift": _merge_shifts([_shift_info(now, n, -n["h"], paired, lost)]),
                               "base_shots": [], "now_shot": n.get("shot") or ""})
            for b, n, i in pairs:
                if _grew(b, n):
                    issues.append({"kind": "커짐", "type": t, "n": i, "_was": [b], "_now": n,
                                   "detail": f"{i}번째, 높이 {b['h']} → {n['h']}px. 내용: {_label(n)[:60]}",
                                   "sig": _sig(n), "shift": _merge_shifts([_shift_info(now, n, b["h"] - n["h"], paired, lost)]),
                                   "base_shots": [b["shot"]] if b.get("shot") else [], "now_shot": n.get("shot") or ""})
    for it in issues:
        if it["kind"] == "교체":
            continue
        if CLICK_INFO and "clicks" in it:
            it["detail"] += ". " + _click_note(it["clicks"], it.pop("lost_links"))
        elif "lost_links" in it:
            it.pop("lost_links")
    return issues


def _click_note(clicks: list[dict] | None, links: int) -> str:
    """없어진 것 안에 클릭 요소가 있었는지 한 줄. 기준에 클릭 기록이 없으면 링크, 버튼 수로 판단한다."""
    n = len(clicks) if clicks is not None else links
    if not n:
        return "클릭 요소 아님 (링크, 버튼 없음 - 끊기는 클릭 데이터 없음)"
    return f"클릭 요소 {n}개 없어짐 (클릭 데이터 끊김)"


def _shift_info(order: list[dict], c: dict, px: int, alive: dict[int, dict], offset: bool) -> dict | None:
    """c 가 px 만큼 줄거나(양수) 늘어(음수) 움직인 바로 아래 영역. 제목처럼 클릭 요소가 없으면 그 아래 첫 클릭 영역도 넣는다.
    order = c 가 들어 있는 페이지 순서 목록, alive = 기준과 지금 둘 다 있는 컴포넌트(id → 짝), offset = 반대 방향 변화도 있는지"""
    if abs(px) < SHIFT_MIN_PX:
        return None
    i = next(k for k, x in enumerate(order) if x is c)
    below = [x for x in order[i + 1:] if id(x) in alive]
    if not below:
        return None
    picks = [below[0]]
    if not below[0]["links"]:
        picks += [x for x in below if x["links"]][:1]
    # 이번에 찍은 캡처가 있으면 그것, 없으면 기준 캡처
    return {"px": px, "offset": offset,
            "below": [{"type": x["type"], "label": _label(x)[:40].strip(), "links": x["links"],
                       "shot": alive[id(x)].get("shot") or x.get("shot") or ""} for x in picks]}


def _merge_shifts(infos: list[dict | None]) -> list[dict]:
    """이어진 컴포넌트가 같이 빠지면 바로 아래 영역이 같다. 그때는 높이를 더해 하나로 적는다."""
    out: list[dict] = []
    for s in infos:
        if s and out and out[-1]["below"] == s["below"]:
            out[-1]["px"] += s["px"]
        elif s:
            out.append(s)
    return out


def _shift_head(s: dict) -> str:
    how, effect = ("짧아져", "올라옴") if s["px"] > 0 else ("길어져", "내려감")
    return f"약 {abs(s['px'])}px {how} 아래 영역이 {effect}"


def _shift_effect(s: dict) -> str:
    return (f"노출, 클릭이 조금 {'늘' if s['px'] > 0 else '줄'} 수 있음"
            + (". 반대로 움직인 컴포넌트도 있어 상쇄될 수 있음" if s["offset"] else ""))


def _shift_text(shifts: list[dict]) -> str:
    """_history.csv 용 한 줄."""
    return " / ".join(f"{_shift_head(s)}: " + " → ".join(f"{x['type']} '{x['label']}'" for x in s["below"])
                      + f" ({_shift_effect(s)})" for s in shifts)


def _same_area(b: dict, n: dict) -> bool:
    """문구가 달라도 같은 영역인가: 클릭 요소(태깅)가 SAME_AREA_RATIO 이상 같다."""
    kb, kn = ({(t["tr"], t["la"]) for t in c.get("clicks") or [] if t["la"]} for c in (b, n))
    return bool(kb and kn) and len(kb & kn) >= SAME_AREA_RATIO * max(len(kb), len(kn))


def _swaps(base: list[dict], now: list[dict]) -> list[tuple[dict, dict]]:
    """같은 자리에서 내용이 갈린 것 [(빠진 기준, 들어온 지금)]. base 는 _align_types 를 거친 것.
    같은 자리 = 앞뒤로 가장 가까운, 그대로 있는 영역 사이. 제목은 제목끼리, 내용은 내용끼리만 짝짓는다."""
    by_n: dict[str, list[dict]] = {}
    for c in now:
        by_n.setdefault(c["type"], []).append(c)
    at_n, mate = {id(c): i for i, c in enumerate(now)}, {}
    for t in dict.fromkeys(c["type"] for c in base):
        for b, n, _ in _match([c for c in base if c["type"] == t], by_n.get(t, []))[0]:
            mate[id(b)] = at_n[id(n)]
    free = [j for j in range(len(now)) if j not in set(mate.values())]
    out = []
    for i, b in enumerate(base):
        if id(b) in mate:
            continue
        lo = next((mate[id(x)] for x in reversed(base[:i]) if id(x) in mate), -1)
        hi = next((mate[id(x)] for x in base[i + 1:] if id(x) in mate), len(now))
        j = next((j for j in free if lo < j < hi and _is_title(now[j]) == _is_title(b)), None)
        if j is not None:
            free.remove(j)
            out.append((b, now[j]))
    return out


def _align_types(base: list[dict], now: list[dict]) -> list[dict]:
    """종류(class 이름)만 바뀐 기준 컴포넌트를 지금 이름으로 맞춘다 (배포마다 class 가 바뀌는 사이트).
    문구가 같은 것 먼저, 없으면 클릭 요소가 거의 같은 것(문구도 같이 바뀐 경우). 뒤의 것은 renamed 를 표시해 문구 변화로 기록한다."""
    from collections import Counter
    extra = Counter(c["type"] for c in now)
    extra.subtract(Counter(c["type"] for c in base))
    out = []
    for b in base:
        text = (b.get("text") or "").strip()
        n = None
        if extra[b["type"]] < 0 and len(text) >= 10:
            n = next((x for x in now if extra[x["type"]] > 0 and (x.get("text") or "").strip() == text), None)
        same_text = n is not None
        if n is None and extra[b["type"]] < 0:
            n = next((x for x in now if extra[x["type"]] > 0 and _same_area(b, x)), None)
        if n:
            extra[b["type"]] += 1
            extra[n["type"]] -= 1
            b = {**b, "type": n["type"], **({} if same_text else {"renamed": 1})}
        out.append(b)
    return out


def _went_empty(b: dict, n: dict) -> bool:
    return ((b["imgs"] + b["links"]) > 0 and (n["imgs"] + n["links"]) == 0) or (
        b["h"] >= EMPTY_MIN_BASE_HEIGHT and n["h"] < b["h"] * EMPTY_HEIGHT_RATIO)


def _lost_clicks(b: dict, n: dict) -> list[dict] | None:
    """기준에 있던 클릭 요소 중 지금 없는 것. 기준에 기록이 없으면(v1.5 전에 잡힌 기준) None."""
    if "clicks" not in b:
        return None
    key = lambda t: (t["tr"], t["la"], "" if t["la"] else t["text"])
    have = {key(t) for t in n.get("clicks") or []}
    return [t for t in b["clicks"] if key(t) not in have]


def _sig(c: dict) -> str:
    """컴포넌트를 알아보는 표식 = 문구. 문구가 없으면(이미지 배너) 첫 이미지 파일명."""
    text = (c.get("text") or "").strip()
    return text if text else "img:" + (c.get("img") or "")


def _label(c: dict) -> str:
    text = (c.get("text") or "").strip()
    if text:
        return text
    return f"(글자 없음, 이미지 {c['img']})" if c.get("img") else "(글자 없음)"


def _match(bl: list[dict], nl: list[dict]) -> tuple[list[tuple[dict, dict, int]], list[dict], list[dict]]:
    """같은 종류의 기준(bl)과 지금(nl) 컴포넌트를 짝짓는다. 같은 표식 먼저, 남은 것은 가장 비슷한 것끼리.
    반환: [(기준, 지금, 기준 순번 1부터)], 짝 없는 기준(= 사라진 것), 짝 없는 지금(= 새로 생긴 것)"""
    from difflib import SequenceMatcher
    ub, un = list(range(len(bl))), list(range(len(nl)))
    pairs: list[tuple[int, int]] = []
    for i in list(ub):
        for j in un:
            if _sig(bl[i]) == _sig(nl[j]):
                pairs.append((i, j))
                ub.remove(i)
                un.remove(j)
                break
    cand = sorted(((SequenceMatcher(None, _sig(bl[i]), _sig(nl[j])).ratio(), -abs(i - j), i, j)
                   for i in ub for j in un), reverse=True)
    for _, _, i, j in cand:
        if i in ub and j in un:
            pairs.append((i, j))
            ub.remove(i)
            un.remove(j)
    pairs.sort()
    return [(bl[i], nl[j], i + 1) for i, j in pairs], [bl[i] for i in ub], [nl[j] for j in un]


def _is_title(c: dict) -> bool:
    return bool((c.get("text") or "").strip()) and not c["imgs"] and not c["links"]


def _name(c: dict) -> str:
    """사람이 알아볼 짧은 이름. 제목은 첫 줄, 나머지는 앞부분 문구."""
    s = ((c.get("head") if _is_title(c) else c.get("text")) or _label(c)).strip()
    return s if len(s) <= 60 else s[:60].rsplit(" ", 1)[0]


def _copy_changes(pairs: list[tuple[dict, dict]]) -> list[dict]:
    """제목과 첫 배너(KV)의 문구 변화. 배너는 자동으로 넘어가므로 문구와 첫 이미지가 둘 다 바뀐 것만 본다."""
    out = []
    for b, n in pairs:
        if b.get("renamed") and _same_area(b, n):       # 제목이 같아도 그 아래 안내 문구가 바뀐 경우
            key = "long" if b.get("long") and n.get("long") else "text"
            if b.get(key) != n.get(key):
                out.append({"was": b[key], "now": n[key], "type": n["type"]})
            continue
        key = "head" if b.get("head") and n.get("head") else "text"
        old, new = (b.get(key) or "").strip(), (n.get(key) or "").strip()
        if not old or not new or old == new:
            continue
        if _is_title(b) and _is_title(n):
            out.append({"was": old, "now": new, "type": n["type"]})
        elif "-kv" in n["type"] and b.get("img") != n.get("img") and b.get("text") != n.get("text"):
            out.append({"was": (b["text"] or "")[:80], "now": (n["text"] or "")[:80], "type": n["type"]})
    return out


def _common_words(copies: list[dict]) -> str:
    """여러 문구에 똑같이 붙거나 빠진 단어. 예: 'Flash' 붙음 5곳"""
    from collections import Counter
    plus, minus = Counter(), Counter()
    for c in copies:
        a, b = c["was"].split(), c["now"].split()
        plus.update(set(b) - set(a))
        minus.update(set(a) - set(b))
    top = lambda cnt: sorted(((n, w) for w, n in cnt.items() if n >= 2 and re.search(r"\w", w)), key=lambda x: -x[0])[:5]
    return ", ".join([f"'{w}' 붙음 {n}곳" for n, w in top(plus)] + [f"'{w}' 빠짐 {n}곳" for n, w in top(minus)])


def _copy_text(copies: list[dict]) -> str:
    common = _common_words(copies)
    return (f"{common}. " if common else "") + " / ".join(f"'{c['was']}' → '{c['now']}'" for c in copies)


def _tagged(c: dict) -> list[dict]:
    return [t for t in c.get("clicks") or [] if t["la"]]


def _click_count(c: dict) -> str:
    rest = [t for t in c.get("clicks") or [] if not t["la"]]
    links, buttons = [t for t in rest if t.get("link")], [t["text"] for t in rest if not t.get("link") and t["text"]]
    if _tagged(c):
        return f"클릭 요소 {len(_tagged(c))}개"
    if links:
        return f"링크 {len(links)}개 (태깅 없음)"
    return "클릭 요소 없음" + (f" ({', '.join(buttons[:3])} 버튼뿐)" if buttons else "")


def _click_show(it: dict) -> dict:
    """메일 표의 클릭 요소 칸: 개수, 새로 생긴 / 없어진 link name 앞부분, 강조할지."""
    side = {k: [t for c in it[k] for t in _tagged(c)] for k in ("was", "now")}
    links = {k: sum(1 for c in it[k] for t in c.get("clicks") or [] if not t["la"] and t.get("link")) for k in ("was", "now")}
    tr = {k: list(dict.fromkeys(t["tr"].split("-")[0] for t in side[k] if t["tr"])) for k in side}
    n = {k: len(side[k]) or links[k] for k in side}
    only = [t["text"] for c in it["now"] for t in c.get("clicks") or [] if not t["la"] and not t.get("link") and t["text"]]
    return {"n_was": n["was"], "n_now": n["now"], "tr_new": [x for x in tr["now"] if x not in tr["was"]],
            "tr_gone": [x for x in tr["was"] if x not in tr["now"]], "buttons": only[:3] if not n["now"] else [],
            "heavy": it["kind"] in ("새로 생김", "교체") and n["now"] > 0}


def _page_diff(was: list[dict], now: list[dict]) -> tuple[list[dict], list[tuple[list[dict], list[dict]]], list[dict]]:
    """페이지 전체를 순서대로 맞춰 사람이 보는 단위로 바뀐 곳을 묶는다.
    반환: 바뀐 곳 [{kind, was, now, detail, clicks}], 나란히 놓을 줄 [(AS-WAS 들, AS-IS 들)], 문구 변화"""
    was = _align_types(was, now)
    by_w: dict[str, list[dict]] = {}
    by_n: dict[str, list[dict]] = {}
    for c in was:
        by_w.setdefault(c["type"], []).append(c)
    for c in now:
        by_n.setdefault(c["type"], []).append(c)
    at_w, at_n = {id(c): i for i, c in enumerate(was)}, {id(c): i for i, c in enumerate(now)}
    ps = sorted((at_w[id(b)], at_n[id(n)]) for t in by_w for b, n, _ in _match(by_w[t], by_n.get(t, []))[0])
    pairs = [(was[i], now[j]) for i, j in ps]
    best: list[list[tuple[int, int]]] = []          # 순서가 어긋나지 않는 짝만 같은 높이에 맞춘다
    for x in ps:
        best.append(max((b for b in best if b[-1][1] < x[1]), key=len, default=[]) + [x])
    rows, i0, j0 = [], 0, 0
    for i, j in max(best, key=len, default=[]) + [(len(was), len(now))]:
        if i > i0 or j > j0:
            rows.append((was[i0:i], now[j0:j]))
        if i < len(was):
            rows.append(([was[i]], [now[j]]))
        i0, j0 = i + 1, j + 1

    mate = {id(b): n for b, n in pairs} | {id(n): b for b, n in pairs}
    copies = _copy_changes(pairs)
    changed = {(c["was"], c["now"]) for c in copies}
    below = lambda c: next((_name(x) for x in now[at_n[id(c)] + 1:] if id(x) in mate), "")
    items: list[dict] = []

    def add(kind: str, w: list[dict], n: list[dict], detail: str, clicks: list[dict] | None = None, **show) -> None:
        """detail = 기록에 남기는 한 줄. show = 메일 표에 칸으로 나눠 보여 줄 값 (where, a, b, note, heavy)"""
        items.append({"kind": kind, "was": w, "now": n, "detail": detail, "clicks": clicks or [], "show": show})

    for left, right in rows:
        if len(left) == len(right) == 1 and mate.get(id(left[0])) is right[0]:
            b, n = left[0], right[0]
            copy = next((c for c in _copy_changes([(b, n)]) if (c["was"], c["now"]) in changed), None)
            size = f"높이 {b['h']:,} → {n['h']:,}px"
            if copy:
                add("문구 바뀜", [b], [n], f"'{copy['was']}' → '{copy['now']}'" + (f". {size}" if _went_empty(b, n) else ""),
                    a=copy["was"], b=copy["now"], note=size if _went_empty(b, n) else "")
            elif _went_empty(b, n):
                add("작아짐" if (n.get("text") or "").strip() else "비어 있음", [b], [n], f"'{_name(b)}' {size}", _lost_clicks(b, n),
                    a=_name(b), b=_name(n), note=size)
            elif _grew(b, n):
                add("커짐", [b], [n], f"'{_name(n)}' {size}", a=_name(b), b=_name(n), note=size)
            continue
        gone, fresh = [c for c in left if id(c) not in mate], [c for c in right if id(c) not in mate]
        # 같은 자리에서 빠진 것과 들어온 것은 '교체' (제목끼리, 내용끼리)
        for g in list(gone):
            n = next((x for x in fresh if _is_title(x) == _is_title(g)), None)
            if n:
                gone = [x for x in gone if x is not g]
                fresh = [x for x in fresh if x is not n]
                prev = next((x for x in reversed(now[:at_n[id(n)]]) if _is_title(x)), None)
                tr = lambda c: ", ".join(dict.fromkeys(t["tr"].split("-")[0] for t in _tagged(c) if t["tr"])) or "없음"
                add("교체", [g], [n], (f"'{_name(prev)}' 아래: " if prev else "") + f"{g['type']} → {n['type']}. "
                    + f"{_click_count(g)} → {_click_count(n)}"
                    + (f". link name 앞부분 {tr(g)} → {tr(n)}" if tr(g) != tr(n) else ""),
                    where=_name(prev) if prev else "", a=g["type"], b=n["type"])
        for side, kind in ((gone, "사라짐"), (fresh, "새로 생김")):
            order = at_w if kind == "사라짐" else at_n
            groups: list[list[dict]] = []           # 제목과 바로 그 아래 내용은 한 영역으로 묶는다
            for c in side:
                if groups and _is_title(groups[-1][-1]) and not _is_title(c) and order[id(c)] == order[id(groups[-1][-1])] + 1:
                    groups[-1].append(c)
                else:
                    groups.append([c])
            for g in groups:
                h, last = sum(c["h"] for c in g), g[-1]
                text = f"'{_name(g[0])}' " + " + ".join(c["type"] for c in g) + f", 높이 {h:,}px"
                kv = next((c for c in now if c["type"] == last["type"] and "-kv" in c["type"] and c is not last), None)
                ratio = f" (첫 배너 {kv['h']:,}px 의 {round(last['h'] / kv['h'] * 100)}%)" if kv and kv["h"] else ""
                text += ratio
                text += f". {_click_count(last)}"
                if kind == "새로 생김":
                    nxt = below(last)
                    add(kind, [], g, text + (f". 아래 '{nxt}' 이 {h:,}px 내려감" if nxt else ""), b=_name(g[0]),
                        note=" + ".join(c["type"] for c in g) + f"\n높이 {h:,}px{ratio}" + (f", 아래 영역이 {h:,}px 내려감" if nxt else ""))
                else:
                    add(kind, g, [], text, [t for c in g for t in c.get("clicks") or []], a=_name(g[0]),
                        note=" + ".join(c["type"] for c in g) + f"\n높이 {h:,}px")
    return items, rows, copies


def _page_compare_width() -> int:
    mini = _PAGE_COMPARE_GAP + PAGE_COMPARE_MINI_WIDTH * 2 + _PAGE_COMPARE_MINI_GAP if PAGE_COMPARE_MINI_WIDTH else 0
    return PAGE_COMPARE_COL_WIDTH * 2 + _PAGE_COMPARE_GAP + mini


def _page_image(rows, items: list[dict], was_sheet, now_sheet, out_dir: Path, prefix: str) -> list[str]:
    """AS-WAS / AS-IS 를 나란히 놓은 이미지. 양쪽에 다 있는 영역은 같은 높이에 맞추고, 바뀐 곳은 번호와 테두리, 나머지는 흐리게."""
    from PIL import Image, ImageDraw, ImageFont
    marks = {id(c): (k, it["kind"], _click_show(it)) for k, it in enumerate(items, 1) for c in it["was"] + it["now"]}
    w, gap, pad, mini = PAGE_COMPARE_COL_WIDTH, _PAGE_COMPARE_GAP, 3, PAGE_COMPARE_MINI_WIDTH
    scale = w / BROWSER_VIEWPORT["width"]
    try:
        font, small, kor = ImageFont.truetype(PAGE_COMPARE_FONT, 14), ImageFont.truetype(PAGE_COMPARE_FONT, 11), True
    except OSError:
        font, small, kor = ImageFont.load_default(), ImageFont.load_default(), False

    def raw(c: dict, sheet):
        rect = c.get("rect")
        if rect and _is_title(c):                   # 제목은 글자 끝이 영역 밖으로 조금 나온다
            rect = {**rect, "h": rect["h"] + _TITLE_BLEED}
        elif rect and id(c) in marks and rect["y"] > _TITLE_BLEED:     # 테두리가 맨 윗줄 글자를 덮지 않게
            rect = {**rect, "y": rect["y"] - _TITLE_BLEED, "h": rect["h"] + _TITLE_BLEED}
        im = _crop(sheet, {"rect": rect}, 10 ** 6) if sheet else None
        if im is None and c.get("shot") and (OUTPUT_DIR / c["shot"]).exists():
            im = Image.open(OUTPUT_DIR / c["shot"]).convert("RGB")
        if im is None:                              # 캡처가 없으면 자리만 회색으로
            im = Image.new("RGB", (BROWSER_VIEWPORT["width"], max(c["h"], 1)), "#DDDDDD")
        return im

    def minimap(comps: list[dict], sheet):
        """실제 비율 그대로 줄인 페이지 전체. 바뀐 곳은 색을 입히고 번호를 적는다."""
        k = mini / BROWSER_VIEWPORT["width"]
        rects = all(c.get("rect") for c in comps)
        spots, yy = [], 0
        for c in comps:
            top = c["rect"]["y"] - comps[0]["rect"]["y"] if rects else yy
            spots.append((round(top * k), max(1, round(c["h"] * k)), c))
            yy = top + c["h"]
        out = Image.new("RGB", (mini, max((t + h for t, h, _ in spots), default=1)), "white")
        for t, h, c in spots:
            im = raw(c, sheet).convert("RGB")
            im = im.resize((max(1, min(mini, round(im.width * k))), max(1, round(im.height * k))), Image.LANCZOS)
            out.paste(im, ((mini - im.width) // 2, t))
        d = ImageDraw.Draw(out)
        for t, h, c in spots:
            if id(c) not in marks:
                continue
            num, kind, _ = marks[id(c)]
            box = (0, max(t, 0), mini, min(t + h, out.height))
            if box[3] > box[1]:
                out.paste(Image.blend(out.crop(box), Image.new("RGB", (mini, box[3] - box[1]), _MARK_COLORS[kind]), 0.3), box[:2])
            d.rectangle((0, t, mini - 1, t + h - 1), outline=_MARK_COLORS[kind], width=2)
            l, tt, r, b = d.textbbox((0, 0), str(num), font=small)
            d.rectangle((0, t, r - l + 6, t + b - tt + 4), fill=_MARK_COLORS[kind])
            d.text((3 - l, t + 2 - tt), str(num), fill="white", font=small)
        return out

    def tile(c: dict, sheet):
        im = raw(c, sheet)
        im = im.resize((min(w, max(1, round(im.width * scale))), max(1, round(im.height * scale))), Image.LANCZOS)
        out = Image.new("RGB", (w, im.height), "white")
        out.paste(im, ((w - im.width) // 2, 0))
        return out if id(c) in marks else Image.blend(out, Image.new("RGB", out.size, "white"), 0.5)

    bar = 22                                        # 번호를 적는 띠. 그림을 가리지 않게 영역 위에 둔다
    placed, y, cuts = [], 0, [0]
    for left, right in rows:
        ends = []
        for x, col, sheet in ((0, left, was_sheet), (w + gap, right, now_sheet)):
            yy = y
            for c in col:
                im = tile(c, sheet)
                yy += bar if id(c) in marks else 0
                placed.append((x, yy, im, c))
                yy += im.height + pad
            ends.append(yy)
        y = max(ends)
        cuts.append(y)
    minis = [minimap([c for r in rows for c in r[k]], s) for k, s in enumerate((was_sheet, now_sheet))] if mini else []
    sheet = Image.new("RGB", (_page_compare_width(), max([y, 1] + [m.height for m in minis])), "#E9EDF0")
    draw = ImageDraw.Draw(sheet)
    if minis:
        draw.rectangle((w * 2 + gap, 0, sheet.width, sheet.height), fill="white")
        for k, m in enumerate(minis):
            sheet.paste(m, (w * 2 + gap * 2 + k * (mini + _PAGE_COMPARE_MINI_GAP), 0))
    click_chips: list[tuple] = []
    for x, yy, im, c in placed:
        sheet.paste(im, (x, yy))
    for x, yy, im, c in placed:
        if id(c) not in marks:
            continue
        num, kind, ck = marks[id(c)]
        draw.rectangle((x, yy, x + w - 1, yy + im.height - 1), outline=_MARK_COLORS[kind], width=3)
        text = f"{num} {_kind_name(kind)}" if kor else str(num)
        if kor and ck["heavy"]:                     # 클릭 요소가 있는 새로 생김, 교체는 개수까지 띠 오른쪽에
            n = ck["n_now" if x else "n_was"]
            if n:
                chip = f"클릭 요소 {n}개"
                l, t, r, b = draw.textbbox((0, 0), chip, font=small)
                click_chips.append((x + w - (r - l) - 18, yy - bar + 4, x + w - 6, yy - 4, chip, _MARK_COLORS[kind]))
        l, t, r, b = draw.textbbox((0, 0), text, font=font)
        draw.rectangle((x, yy - bar, x + w - 1, yy), fill=_MARK_COLORS[kind])
        draw.text((x + 6 - l, yy - bar + (bar - (b - t)) // 2 - t), text, fill="white", font=font)
    for x1, y1, x2, y2, chip, color in click_chips:
        l, t, r, b = draw.textbbox((0, 0), chip, font=small)
        draw.rectangle((x1, y1, x2, y2), fill="#FFFFFF")
        draw.text(((x1 + x2 - (r - l)) // 2 - l, (y1 + y2 - (b - t)) // 2 - t), chip, fill=color, font=small)
    out_dir.mkdir(parents=True, exist_ok=True)
    files, top = [], 0
    while top < sheet.height:                       # 되도록 영역 경계에서 나눈다
        ok = [c for c in cuts if top < c <= top + _PAGE_COMPARE_SLICE]
        end = ok[-1] if ok else min(top + _PAGE_COMPARE_SLICE, sheet.height)
        p = out_dir / f"{prefix}_compare_{len(files) + 1}.jpg"
        sheet.crop((0, top, sheet.width, end)).save(p, quality=75)
        files.append(p.relative_to(OUTPUT_DIR).as_posix())
        top = end
    return files


def _add_page_changes(res: dict, base: list[dict], now: list[dict], last: Path, fresh: Path, out_dir: Path) -> None:
    """직전 실행의 페이지(없으면 기준)와 지금을 비교해 문구 변화(res['copy'])를 적고, 바뀐 곳이 많으면 전체 비교 이미지를 문제에 붙인다."""
    from PIL import Image
    prev = _load_last_page(last)
    was = prev["components"] if prev else base
    items, rows, copies = _page_diff(was, now)
    if COPY_CHANGE_LOG:
        res["copy"] = copies
    n = sum(it["kind"] != "문구 바뀜" for it in items)
    if not (COMP_SHOTS and PAGE_COMPARE_MIN and res["issues"] and n >= PAGE_COMPARE_MIN):
        return
    was_sheet = Image.open(last).convert("RGB") if prev else None
    now_sheet = Image.open(fresh).convert("RGB") if fresh.exists() else None
    kinds = [it["kind"] for it in items]
    kinds_text = ", ".join(f"{_kind_name(k)} {kinds.count(k)}" for k in dict.fromkeys(kinds))
    hw, hn = sum(c["h"] for c in was), sum(c["h"] for c in now)
    move = f"{abs(hn - hw):,}px {'길어짐' if hn > hw else '짧아짐'}" if hn != hw else "변화 없음"
    common = _common_words(copies)
    pc = {"items": [{"no": k, "kind": it["kind"], "detail": it["detail"], "show": {**it["show"], **_click_show(it)}, "clicks": it["clicks"] if it["kind"] in ("사라짐", "비어 있음") else []}
                    for k, it in enumerate(items, 1)],
          "kinds": kinds_text, "heights": [hw, hn], "was_at": prev["at"] if prev else "기준 저장 때",
          "summary": f"{kinds_text}. 본문 높이 {hw:,} → {hn:,}px ({move})" + (f". 제목 문구에 공통으로 {common}" if common else ""),
          "images": _page_image(rows, items, was_sheet, now_sheet, out_dir, res["site"])}
    for it in res["issues"]:
        it["page_compare"] = pc


def _spot_image(sheet, y: float, path: Path) -> str:
    """없어진 영역이 있던 자리(y)의 지금 모습. 위아래를 함께 담고 자리를 선으로 표시한다."""
    from PIL import Image, ImageDraw, ImageFont
    top, bar = max(0, round(y) - SPOT_ABOVE_PX), 44
    up = sheet.crop((0, top, sheet.width, round(y)))
    down = sheet.crop((0, round(y), sheet.width, min(sheet.height, round(y) + SPOT_BELOW_PX)))
    im = Image.new("RGB", (sheet.width, up.height + bar + down.height), _MARK_COLORS["사라짐"])
    im.paste(up, (0, 0))
    im.paste(down, (0, up.height + bar))
    try:
        ImageDraw.Draw(im).text((sheet.width // 2, up.height + bar // 2), "이 자리에 있던 영역이 없어짐", fill="white",
                                font=ImageFont.truetype(PAGE_COMPARE_FONT, 26), anchor="mm")
    except OSError:
        pass                                    # 한글 글꼴이 없으면 띠만 넣는다
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path, quality=SHOT_JPEG_QUALITY)
    return path.relative_to(OUTPUT_DIR).as_posix()


def _area_image(sheet, rect: dict, window: int, text: str, path: Path) -> str:
    """영역 전체를 줄인 그림. 끝나는 자리에 띠를 긋고, 그 아래 이어지는 영역도 window 높이까지 함께 담는다."""
    from PIL import Image, ImageDraw, ImageFont
    k = AREA_IMAGE_WIDTH * 2 / sheet.width              # 메일에 보이는 폭의 2배로 저장해 글자가 뭉개지지 않게
    top, end = round(rect["y"]), min(round(rect["y"] + rect["h"]), sheet.height)
    bottom, bar, w = min(top + window, sheet.height), 44, AREA_IMAGE_WIDTH * 2
    small = lambda a, b: sheet.crop((0, a, sheet.width, b)).resize((w, max(1, round((b - a) * k))), Image.LANCZOS)
    area = small(top, end)
    below = small(end, bottom) if bottom > end else None
    im = Image.new("RGB", (w, area.height + bar + (below.height if below else 0)), "white")
    im.paste(area, (0, 0))
    if below:
        im.paste(Image.blend(below, Image.new("RGB", below.size, "white"), 0.35), (0, area.height + bar))
    d, color = ImageDraw.Draw(im), _MARK_COLORS["교체"]
    d.rectangle((0, 0, w - 1, area.height), outline=color, width=4)
    d.rectangle((0, area.height, w, area.height + bar), fill=color)
    try:
        d.text((w // 2, area.height + bar // 2), text, fill="white", font=ImageFont.truetype(PAGE_COMPARE_FONT, 22), anchor="mm")
    except OSError:
        pass                                    # 한글 글꼴이 없으면 띠만 넣는다
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path, quality=SHOT_JPEG_QUALITY)
    return path.relative_to(OUTPUT_DIR).as_posix()


def _area_pair(was_sheet, was_rect: dict, now_sheet, now_rect: dict, out_dir: Path, k: int) -> list[str]:
    """[AS-WAS 그림, AS-IS 그림]. 둘은 같은 비율, 같은 높이 범위라 길이 차이가 그대로 보인다."""
    a, b = was_rect["h"], now_rect["h"]
    window = max(a, b) + AREA_BELOW_PX
    diff = f"{abs(a - b):,}px " + ("짧아져 아래 영역이 올라옴" if b < a else "길어져 아래 영역이 내려감") if abs(a - b) >= SHIFT_MIN_PX else "길이 그대로"
    return [_area_image(was_sheet, was_rect, window, f"영역 끝 (높이 {a:,}px)", out_dir / f"area_{k:02d}_was.jpg"),
            _area_image(now_sheet, now_rect, window, f"영역 끝 (높이 {b:,}px), {diff}", out_dir / f"area_{k:02d}_now.jpg")]


def _add_context_shots(issues: list[dict], last: Path, fresh: Path, out_dir: Path) -> None:
    """AS-WAS 를 직전 실행 캡처에서 잘라 바꾸고(없으면 기준 캡처 그대로) 시각을 적는다. 사라짐에는 그 자리의 지금 모습을 붙인다."""
    from PIL import Image
    prev = _load_last_page(last)
    was_sheet = Image.open(last).convert("RGB") if prev else None
    now_sheet = Image.open(fresh).convert("RGB") if fresh.exists() else None
    for k, it in enumerate(issues):
        shots = []
        for j, b in enumerate(it.get("_was", [])[:COMPARE_MAX_GONE_SHOTS]):
            c = next((x for x in prev["components"] if _sig(x) == _sig(b)), None) if prev else None
            im = _crop(was_sheet, c, COMP_SHOT_MAX_HEIGHT) if c else None
            if im is not None and im.width and im.height:
                p = out_dir / f"was_{k:02d}_{j}.jpg"
                p.parent.mkdir(parents=True, exist_ok=True)
                im.save(p, quality=SHOT_JPEG_QUALITY)
                shots.append(p.relative_to(OUTPUT_DIR).as_posix())
        if shots and len(shots) >= len(it.get("base_shots") or []):
            it["base_shots"], it["was_at"] = shots, prev["at"]
        n = it.get("_now")
        if n and prev and now_sheet and n.get("rect"):      # 내용 교체, 커짐: 잘린 그림 대신 영역 전체
            c = next((x for x in prev["components"] if _sig(x) == _sig(it["_was"][0])), None)
            if c and c.get("rect"):
                it["area_shots"] = _area_pair(was_sheet, c["rect"], now_sheet, n["rect"], out_dir, k)
        ys: list[float] = []
        for y in it.get("_spot", []):
            if y is not None and not any(abs(y - x) < SHIFT_MIN_PX for x in ys):
                ys.append(y)
        if now_sheet and ys:
            it["spot_shots"] = [_spot_image(now_sheet, y, out_dir / f"spot_{k:02d}_{j}.jpg")
                                for j, y in enumerate(ys[:COMPARE_MAX_GONE_SHOTS])]


def _shot_time(rel: str) -> str:
    """기준 캡처 파일명(YYMMDD_HHMM_…)에서 찍은 시각."""
    m = re.match(r"(\d\d)(\d\d)(\d\d)_(\d\d)(\d\d)_", Path(rel).name)
    return "20{}-{}-{} {}:{}".format(*m.groups()) if m else ""


def _load_last_page(last: Path) -> dict | None:
    try:
        return json.loads(last.with_suffix(".json").read_text(encoding="utf-8")) if last.exists() else None
    except (OSError, ValueError):
        return None


def _save_last_page(last: Path, fresh: Path, comps: list[dict]) -> None:
    fresh.replace(last)
    last.with_suffix(".json").write_text(json.dumps({"at": datetime.now().strftime("%Y-%m-%d %H:%M"), "components": comps},
                                                    ensure_ascii=False), encoding="utf-8")


def issue_key(url: str, it: dict) -> str:
    return f"{url}|{it['kind']}|{it['type']}|{it['n']}"


def merge_baseline(base: list[dict], now: list[dict], swapped: bool = False) -> list[dict]:
    """개수가 같거나 늘어난 종류는 지금 상태로 바꾸고, 줄어든 종류는 기준을 그대로 둔다. 순서는 지금 페이지 순서.
    swapped = 교체로 알린 페이지. 바뀐 내용을 기준으로 받고 빠진 것은 기준에서 뺀다."""
    base = _align_types(base, now)
    if swapped:
        gone = {id(b) for b, _ in _swaps(base, now)}
        base = [b for b in base if id(b) not in gone]
    by_b: dict[str, list[dict]] = {}
    by_n: dict[str, list[dict]] = {}
    for c in base:
        by_b.setdefault(c["type"], []).append(c)
    for c in now:
        by_n.setdefault(c["type"], []).append(c)
    keep_now = {t for t, nl in by_n.items() if len(nl) >= len(by_b.get(t, []))}
    # 기준 캡처는 처음 찍은 것을 유지한다 (같은 종류에서 _match 로 짝지은 것). 기준에 없으면 이번에 찍은 것
    # (전에는 순번으로 짝지어, 중간에 새 컴포넌트가 끼면 캡처가 다른 컴포넌트에 붙었다)
    for t in keep_now:
        for b, n, _ in _match(by_b.get(t, []), by_n[t])[0]:
            if b.get("shot") or ("shot" in b and "shot" not in n):
                n["shot"] = b["shot"]
    # 비어 버린 것은 비기 전 기준을 남긴다. 빈 상태를 기준으로 받으면 다음 실행에 '복구됨' 으로 잘못 나간다
    held = {id(n): b for t in keep_now for b, n, _ in _match(by_b.get(t, []), by_n[t])[0] if _went_empty(b, n)}
    out = [held.get(id(c), c) for c in now if c["type"] in keep_now]
    # 기준에 남긴 것은 원래 있던 자리(앞 컴포넌트 바로 뒤)에 넣는다. 끝에 몰아 두면 '바로 아래 영역' 을 못 찾는다
    place = {id(b): held.get(id(n), n) for t in keep_now for b, n, _ in _match(by_b.get(t, []), by_n[t])[0]}
    at = 0
    for b in base:
        x = place.get(id(b))
        if x is None and b["type"] not in keep_now:
            out.insert(at, b)
            x = b
        if x is not None:
            at = 1 + next(k for k, y in enumerate(out) if y is x)
    return out


# ─── 상태 파일 ─────────────────────────────────────────────────────

def _load_json(name: str) -> dict:
    p = OUTPUT_DIR / name
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            logger.warning("⚠️ %s 를 읽지 못해 빈 상태로 시작", name)
    return {}


def _save_json(name: str, data: dict) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    tmp = OUTPUT_DIR / (name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(OUTPUT_DIR / name)


def _prune_baseline_shots(baseline: dict) -> None:
    """기준에서 더 이상 가리키지 않는 기준 캡처(기준을 다시 잡아 바뀐 것 등)를 지운다."""
    root = OUTPUT_DIR / BASELINE_SHOT_SUBDIR
    if not root.exists():
        return
    used = {c.get("shot") for v in baseline.values() for c in v.get("components", []) if c.get("shot")}
    removed = 0
    for p in root.rglob("*.jpg"):
        if p.relative_to(OUTPUT_DIR).as_posix() not in used:
            try:
                p.unlink()
                removed += 1
            except OSError:
                pass
    if removed:
        logger.info("🧹 쓰지 않는 기준 캡처 %d장 삭제", removed)


def _append_history(rows: list[list[str]]) -> None:
    p = OUTPUT_DIR / HISTORY_CSV
    new = not p.exists()
    import csv
    with p.open("a", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["run_at", "site", "url", "components", "kind", "type", "n", "detail"])
        w.writerows(rows)


# ─── 메일 ──────────────────────────────────────────────────────────

def _outlook_app():
    import subprocess, sys as _sys, time as _time, win32com.client as _w
    exe = _sys.executable
    if exe.lower().endswith("pythonw.exe"):
        exe = exe[:-len("pythonw.exe")] + "python.exe"
    probe = ('import win32com.client as w; '
             'print(w.Dispatch("Outlook.Application").GetNamespace("MAPI").GetDefaultFolder(6).Name)')
    for attempt in (1, 2):
        try:
            r = subprocess.run([exe, "-c", probe], timeout=OUTLOOK_PROBE_TIMEOUT_SEC,
                               capture_output=True, creationflags=0x08000000)
            if r.returncode == 0 and r.stdout.strip():
                return _w.Dispatch("Outlook.Application")
            reason = "오류: " + r.stderr.decode("utf-8", "replace").strip()[-200:]
        except subprocess.TimeoutExpired:
            reason = f"{OUTLOOK_PROBE_TIMEOUT_SEC}초 응답 없음"
        logger.warning("⚠ Outlook 확인 실패 (%d회차, %s) → 창 없는 OUTLOOK.EXE 재시작", attempt, reason)
        ps = ("Get-CimInstance Win32_Process -Filter \"Name='OUTLOOK.EXE'\" | "
              "Where-Object { $_.CommandLine -match '-Embedding' } | "
              "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
        subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                       capture_output=True, timeout=60, creationflags=0x08000000)
        _time.sleep(OUTLOOK_RESTART_WAIT_SEC)
    raise RuntimeError("Outlook 연결 실패: 창 없는 OUTLOOK.EXE 를 재시작해도 응답 없음")


def _self_address(ns) -> str:
    user = ns.CurrentUser
    try:
        ex = user.AddressEntry.GetExchangeUser()
        if ex is not None and ex.PrimarySmtpAddress:
            return ex.PrimarySmtpAddress
    except Exception:
        pass
    return user.Address


def _group_rows(rows: list[dict]) -> list[dict]:
    """같은 site 에서 같은 상태, 같은 종류, 같은 표식(sig)인 문제를 한 건으로 묶는다. 묶인 페이지는 urls, 페이지 캡처는 shots.
    sig 가 없는 문제(열기 실패, v1.3 전에 저장된 알림)는 묶지 않는다."""
    groups: dict[tuple, dict] = {}
    for r in sorted(rows, key=lambda x: (x["site"], x["url"])):
        k = (r["site"], r["kind"], r["type"], r.get("sig") or "\0" + r["url"])
        g = groups.get(k)
        if g is None:
            groups[k] = g = {**r, "urls": [], "page_shots": [], "shifts": []}
        elif not g.get("base_shots") and r.get("base_shots"):
            g["base_shots"] = r["base_shots"]
        g["urls"].append(r["url"])
        g["shifts"].append(r.get("shift") or [])        # 아래 영역은 페이지마다 다르다 (urls 와 같은 순서)
        if r.get("page_shot"):
            g["page_shots"].append(r["page_shot"])
    return list(groups.values())


def _pages_html(g: dict) -> str:
    import html as _h
    links = "<br>".join(f'<a href="{_h.escape(u)}">{_h.escape(u)}</a>' for u in g["urls"])
    return (f"<b>{len(g['urls'])}개 페이지</b><br>" if len(g["urls"]) > 1 else "") + links


def _compare_html(rows: list[dict], images: list[tuple[str, Path]], heading: bool = True) -> str:
    """새 문제마다 기준 캡처 / 지금 캡처를 나란히. images 에 (cid, 경로) 를 채운다."""
    import html as _h
    esc = _h.escape

    def img(rel: str, width: int = COMPARE_IMAGE_WIDTH) -> str:
        p = OUTPUT_DIR / rel
        if not rel or not p.exists():
            return ""
        cid = f"wmmb{len(images)}"
        images.append((cid, p))
        return f'<img src="cid:{cid}" width="{width}" style="border:1px solid #ccc">'

    out, slots = [], _load_json(TAG_SLOTS_JSON)
    for r in rows:
        whole = bool(r.get("area_shots")) and all((OUTPUT_DIR / s).exists() for s in r["area_shots"])
        base_imgs = "" if whole else "<br>".join(x for x in (img(s) for s in r.get("base_shots") or []) if x)
        now_img = "" if whole else img(r.get("now_shot") or "")
        if not base_imgs and not now_img and r["kind"] not in ("사라짐", "비어 있음", *_GROW_KINDS):
            continue
        was_at = (r.get("was_at") or _shot_time((r.get("base_shots") or [""])[0])) if base_imgs or whole else ""
        left = base_imgs or ('<span style="color:#999">없었음</span>' if r["kind"] == "새로 생김" else "") or '<span style="color:#999">기준 캡처 없음 (캡처 기능 추가 전에 잡힌 기준)</span>'
        area = [img(s, AREA_IMAGE_WIDTH) for s in r.get("area_shots") or []]
        if len(area) == 2 and all(area):
            left, now_img = area
        spots = "<br>".join(x for x in (img(s) for s in r.get("spot_shots") or []) if x)
        right = now_img or spots or ('<span style="color:#c00">없어짐</span>' if r["kind"] == "사라짐"
                            else '<span style="color:#999">캡처 없음</span>')
        head = (f'<p style="margin:14px 0 4px"><b>{esc(r["site"])}</b>, {_kind_name(r["kind"])}, '
                   f'<code>{esc(r["type"])}</code><br>'
                   + (f'{len(r["urls"])}개 페이지' if any(r["shifts"]) and len(r["urls"]) > 1 else _pages_html(r)) + '</p>')
        out.append((head if heading else "") +
                   '<table style="border-collapse:collapse;font-size:9pt" border="1" cellpadding="4">'
                   f'<tr style="background:#eee"><th>AS-WAS{f" ({was_at})" if was_at else ""}</th>'
                   f'<th>{"AS-IS (있던 자리의 지금 모습)" if spots else "AS-IS"}</th></tr>'
                   f'<tr><td valign="top">{left}</td><td valign="top">{right}</td></tr></table>'
                   + _shift_html(r, img) + _clicks_html(r, slots))
    if not out:
        return ""
    return ('<p style="margin-top:18px"><b>AS-WAS / AS-IS 비교</b></p>' if heading else "") + "".join(out)


def _split_pages(rows: list[dict]) -> tuple[list[list[dict]], list[dict]]:
    """전체 페이지 비교가 있는 문제는 페이지마다 한 묶음으로, 나머지는 그대로."""
    pages: dict[str, list[dict]] = {}
    for r in rows:
        if r.get("page_compare"):
            pages.setdefault(r["url"], []).append(r)
    return list(pages.values()), [r for r in rows if not r.get("page_compare")]


def _copy_html(copies: list[dict]) -> str:
    import html as _h
    esc = _h.escape
    return ('<table style="border-collapse:collapse;font-size:9pt" border="1" cellpadding="4"><tr style="background:#eee"><th>AS-WAS</th><th>AS-IS</th></tr>'
            + "".join(f'<tr><td>{esc(c["was"])}</td><td>{esc(c["now"])}</td></tr>' for c in copies) + "</table>")


def _word_diff(a: str, b: str) -> tuple[str, str]:
    """두 문구를 단어로 맞춰, 그대로인 단어는 회색, 빠진 단어와 붙은 단어는 진하게."""
    import difflib
    import html as _h
    ta, tb = (re.findall(r"\s+|\S+", x) for x in (a, b))
    gray = lambda ts: f'<span style="color:#A0A0A0">{_h.escape("".join(ts))}</span>' if ts else ""
    mark = lambda ts, st: f'<b style="{st}">{_h.escape("".join(ts))}</b>' if ts else ""
    oa, ob = [], []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, ta, tb, autojunk=False).get_opcodes():
        oa.append(gray(ta[i1:i2]) if op == "equal" else mark(ta[i1:i2], "color:#8A4B47"))
        ob.append(gray(tb[j1:j2]) if op == "equal" else mark(tb[j1:j2], "color:#0B5D57;background:#D9F2EE"))
    return "".join(oa), "".join(ob)


def _change_table(items: list[dict], w: int) -> str:
    """바뀐 곳 목록. 클릭 요소가 있는 새로 생김, 교체 줄은 바탕색과 배지로 강조한다."""
    import html as _h
    esc, dash = _h.escape, '<span style="color:#BBBBBB">-</span>'
    small = lambda t: f'<br><span style="color:#888;font-size:8pt">{esc(t).replace(chr(10), "<br>")}</span>' if t else ""
    out = [f'<table width="{w}" style="border-collapse:collapse;font-size:9.5pt" border="1" bordercolor="#DDDDDD" cellpadding="6">'
           '<tr style="background:#eee"><th width="30">번호</th><th width="96">상태</th><th width="350">AS-WAS</th>'
           '<th width="350">AS-IS</th><th>클릭 요소</th></tr>']
    for it in items:
        sh, color = it["show"], _MARK_COLORS[it["kind"]]
        a, b = sh.get("a", ""), sh.get("b", "")
        if a and b:
            a, b = _word_diff(a, b)
        else:
            a, b = (f"<b>{esc(x)}</b>" if x else dash for x in (a, b))
        where = f'<span style="color:#888;font-size:8pt">{esc(sh["where"])} 아래</span><br>' if sh.get("where") else ""
        n0, n1 = sh["n_was"], sh["n_now"]
        if sh["heavy"]:
            click = (f'<span style="background:{color};color:#ffffff;font-size:9pt;font-weight:bold">&nbsp;'
                     + (f"{n0} → {n1}개" if it["kind"] == "교체" else f"{n1}개") + "&nbsp;</span>")
            if it["kind"] == "교체":
                click += "".join(f'<br><span style="font-size:8pt"><b style="color:#0B5D57">+ {esc(x)}</b></span>' for x in sh["tr_new"])
                click += "".join(f'<br><span style="font-size:8pt;color:#8A4B47">- {esc(x)}</span>' for x in sh["tr_gone"])
        elif it["kind"] in ("사라짐", "비어 있음") and n0:
            click = f'<b style="color:{color}">{n0}개 없어짐</b>'
        elif it["kind"] in ("새로 생김", "교체", "사라짐"):
            click = '<span style="color:#888">없음' + (f"<br>({esc(', '.join(sh['buttons']))} 버튼뿐)" if sh["buttons"] else "") + "</span>"
        else:
            click = dash
        note = small(sh.get("note", ""))
        out.append(f'<tr{" bgcolor=" + chr(34) + "#F1F6F6" + chr(34) if sh["heavy"] else ""}>'
                   f'<td align="center"><b style="color:{color}">{it["no"]}</b></td><td nowrap><b style="color:{color}">{esc(_kind_name(it["kind"]))}</b></td>'
                   f'<td>{where if a != dash else ""}{a}{note if it["kind"] == "사라짐" else ""}</td>'
                   f'<td>{where}{b}{"" if it["kind"] == "사라짐" else note}</td><td>{click}</td></tr>')
    return "".join(out) + "</table>"


def _page_compare_html(r: dict, images: list[tuple[str, Path]], heading: bool = True) -> str:
    """여러 곳이 바뀐 페이지 하나: 번호 목록 + 전체 페이지 AS-WAS / AS-IS + 없어진 클릭 요소."""
    import html as _h
    esc = _h.escape
    pc, w = r["page_compare"], _page_compare_width()
    out = []
    if heading:
        out.append(f'<p style="margin:18px 0 6px"><b>{esc(r["site"])} 한 페이지에서 {len(pc["items"])}곳 바뀜</b><br>'
                   f'{_pages_html({"urls": [r["url"]]})}<br>{esc(pc["summary"])}</p>')
    out.append(_change_table(pc["items"], w))
    trs = []
    for rel in pc["images"]:
        p = OUTPUT_DIR / rel
        if p.exists():
            cid = f"wmmb{len(images)}"
            images.append((cid, p))
            trs.append(f'<tr><td colspan="{4 if PAGE_COMPARE_MINI_WIDTH else 2}" style="padding:0;font-size:0;line-height:0"><img src="cid:{cid}" width="{w}" style="display:block;border:0"></td></tr>')
    out.append(f'<table cellspacing="0" cellpadding="0" width="{w}" style="border-collapse:collapse;margin-top:10px">'
               f'<tr style="background:#eee"><th width="{PAGE_COMPARE_COL_WIDTH + _PAGE_COMPARE_GAP // 2}" style="padding:4px 0">AS-WAS ({esc(pc["was_at"])})</th>'
               f'<th width="{PAGE_COMPARE_COL_WIDTH + _PAGE_COMPARE_GAP}" style="padding:4px 0">AS-IS</th>'
               + (f'<th width="{PAGE_COMPARE_MINI_WIDTH + _PAGE_COMPARE_GAP // 2 + _PAGE_COMPARE_MINI_GAP // 2}" style="padding:4px 0;font-size:8pt">AS-WAS<br>{pc["heights"][0]:,}px</th>'
                  f'<th width="{PAGE_COMPARE_MINI_WIDTH + _PAGE_COMPARE_MINI_GAP // 2}" style="padding:4px 0;font-size:8pt">AS-IS<br>{pc["heights"][1]:,}px</th>' if PAGE_COMPARE_MINI_WIDTH else "") + "</tr>"
               + "".join(trs) + '</table><p style="margin:4px 0;color:#888;font-size:9pt">번호 = 위 목록의 번호. 흐린 부분은 그대로인 영역, 빈 칸은 반대쪽에만 있는 영역.' + (' 오른쪽 작은 그림은 실제 비율의 페이지 전체 길이' if PAGE_COMPARE_MINI_WIDTH else '') + '</p>')
    slots = _load_json(TAG_SLOTS_JSON)
    for it in pc["items"]:
        if it["clicks"]:
            out.append(f'<p style="margin:10px 0 0;font-size:9pt"><b>{it["no"]}번</b></p>'
                       + _clicks_html({"site": r["site"], "kind": "사라짐", "clicks": it["clicks"]}, slots))
    return "".join(out)


_STILL_LABEL = {"사라짐": "현재도 없음", "대부분 사라짐": "현재도 대부분 없음"}     # 아직 안 끝난 건의 표시
MOVED_KIND = "URL 바뀜"      # 다른 URL 로 넘어가 비교하지 않은 페이지 (_history.csv, APPENDIX)
VOID_KIND = "오탐"            # _events.json 에서 kind 를 이렇게 바꾸면 기록 건수에서 뺀다
PAGE_GRID_MARK = 'class="pages"'
_GROW_KINDS = ("새로 생김", "커짐", "교체")       # 한 번만 알리고 바로 기준에 넣는 것
# 사람에게 보여 줄 상태 이름과 뜻. 왼쪽(내부 이름)은 _history.csv, _alert_state.json, _events.json 에 그대로 쓴다
_KIND_TEXT = {
    "사라짐": ("영역 없어짐", "페이지는 그대로 열리고, 그 안의 이 영역만 없어짐"),
    "새로 생김": ("새 영역 생김", "전에 없던 영역이 추가됨"),
    "교체": ("영역 내용 교체", "자리는 그대로, 안의 내용이 다른 것으로 바뀜"),
    "문구 바뀜": ("문구만 바뀜", "영역과 클릭 요소는 그대로"),
    "비어 있음": ("영역이 비어 있음", "자리는 있으나 내용이 안 보임"),
    "작아짐": ("영역 작아짐", "영역은 그대로, 높이가 크게 줄어듦"),
    "커짐": ("영역 커짐", "영역은 그대로, 높이가 크게 늘어남"),
    "대부분 사라짐": ("영역 대부분 없어짐", "페이지는 열리지만 영역이 절반 넘게 안 보임 (로드 실패일 수도 있음)"),
    "열기 실패": ("페이지 열기 실패", "페이지가 안 열리거나 내용이 없음"),
}


def _kind_name(kind: str) -> str:
    return _KIND_TEXT.get(kind, (kind, ""))[0]


def _kind_html(kind: str) -> str:
    name, mean = _KIND_TEXT.get(kind, (kind, ""))
    return (f'<b style="color:{_MARK_COLORS.get(kind, "#C0504D")}">{name}</b>'
            + (f'<br><span style="color:#888;font-size:8.5pt">{mean}</span>' if mean else ""))


def _shift_html(g: dict, img) -> str:
    """움직인 바로 아래 영역(컴포넌트 종류, 문구, 이미지)을 페이지마다 한 칸씩, PAGE_GRID_COLS 칸 표로."""
    import html as _h
    esc = _h.escape
    if not any(g["shifts"]):
        return ""
    heads = {(_shift_head(s), _shift_effect(s)) for shifts in g["shifts"] for s in shifts}
    same = len(heads) == 1              # 모든 페이지가 같으면 표 위에 한 번만 적는다
    cells = []
    for url, shifts in zip(g["urls"], g["shifts"]):
        name = url.split("://", 1)[-1].split("/", 1)[-1]
        out = [f'<a href="{esc(url)}"><b>{esc(name)}</b></a>']
        for s in shifts:
            if not same:
                out.append(f"{_shift_head(s)} ({_shift_effect(s)})")
            for k, x in enumerate(s["below"]):
                out.append(("바로 아래: " if k == 0 else "그 아래 첫 클릭 영역: ") + f'<code>{esc(x["type"])}</code><br>'
                           + esc(x["label"]) + ("" if x["links"] else ' <span style="color:#888">(클릭 요소 아님)</span>'))
                out.append(img(x["shot"], PAGE_GRID_IMAGE_WIDTH) or '<span style="color:#999">캡처 없음</span>')
        if not shifts:
            out.append('<span style="color:#888">움직인 아래 영역 없음</span>')
        cells.append(f'<td valign="top" width="{PAGE_GRID_IMAGE_WIDTH + 10}">' + "<br>".join(out) + "</td>")
    n = PAGE_GRID_COLS
    trs = "".join("<tr>" + "".join(cells[i:i + n]) + "</tr>" for i in range(0, len(cells), n))
    head = " (".join(next(iter(heads))) + ")" if same else "움직인 아래 영역"
    return (f'<p style="margin:8px 0 2px;font-size:9pt"><b>{esc(head)}</b></p>'
            f'<table {PAGE_GRID_MARK} style="border-collapse:collapse;font-size:9pt" border="1" cellpadding="4">' + trs + "</table>")


def _clicks_html(r: dict, slots: dict) -> str:
    """사라진 클릭 요소의 link name 과 콜 값 표."""
    import html as _h
    esc = _h.escape
    if not CLICK_INFO or r["kind"] not in ("사라짐", "비어 있음", "교체") or "clicks" not in r:
        return ""
    if r["clicks"] is None:
        return '<p style="margin:4px 0;color:#666;font-size:9pt">없어진 클릭 요소: 기준에 기록 없음 (v1.5 전에 잡힌 기준)</p>'
    if not r["clicks"]:
        return '<p style="margin:4px 0;color:#666;font-size:9pt"><b>클릭 요소 아님</b> - 링크, 버튼이 없어 끊기는 클릭 데이터 없음</p>'
    out = [f'<p style="margin:6px 0 2px;font-size:9pt"><b>없어진 클릭 요소 {len(r["clicks"])}개</b></p>'
           '<table style="border-collapse:collapse;font-size:9pt" border="1" cellpadding="4">'
           '<tr style="background:#eee"><th>버튼</th><th>link name</th><th>콜 값</th></tr>']
    for t in r["clicks"][:CLICK_MAX_IN_MAIL]:
        name, val, note = _call_info(r["site"], t, slots)
        cell = "<br>".join(x for x in (esc(val).replace("\n", "<br>"), f'<span style="color:#888">{esc(note)}</span>' if note else "") if x)
        out.append(f'<tr><td>{esc(t["text"])}</td><td>{esc(name)}</td><td>{cell}</td></tr>')
    out.append("</table>")
    if len(r["clicks"]) > CLICK_MAX_IN_MAIL:
        out.append(f'<p style="margin:2px 0;font-size:9pt">외 {len(r["clicks"]) - CLICK_MAX_IN_MAIL}개</p>')
    return "".join(out)


def _mail_html(new: list[dict], recovered: list[dict],
               images: list[tuple[str, Path]] | None = None, notices: list[dict] = ()) -> str:
    import html as _h
    esc = _h.escape

    def table(rows: list[dict]) -> str:
        out = ['<table style="border-collapse:collapse;font-size:10pt" border="1" cellpadding="4">'
               '<tr style="background:#eee"><th>site</th><th>페이지</th><th width="160">상태</th><th>컴포넌트</th><th>내용</th></tr>']
        for r in rows:
            out.append(f'<tr><td>{esc(r["site"])}</td><td>{_pages_html(r)}</td>'
                       f'<td>{_kind_html(r["kind"])}</td><td>{esc(r["type"])}</td><td>{esc(r["detail"])}</td></tr>')
        out.append("</table>")
        return "".join(out)

    pages, new = _split_pages(new) if images is not None else ([], new)
    new, recovered = _group_rows(new), _group_rows(recovered)
    parts = ['<div style="font-family:Malgun Gothic,Arial;font-size:10.5pt">']
    if MAIL_INTRO:
        parts.append(f'<p style="color:#5B666B">{esc(MAIL_INTRO)}</p>')
    if new:
        parts.append(f"<p><b>바뀐 곳 {len(new)}건</b></p>" + table(sorted(new, key=lambda r: r["kind"] in _GROW_KINDS)))
        if images is not None and COMP_SHOTS:
            parts.append(_compare_html(new, images))
    for rows in pages:
        parts.append(_page_compare_html(rows[0], images))
    if recovered:
        parts.append(f"<p><b>복구됨 {len(recovered)}건</b></p>" + table(recovered))
    if notices:
        parts.append('<p style="color:#5B666B;margin-top:16px"><b>※ 이전 메일 정정</b><br>'
                     + "<br>".join(esc(n["text"]) for n in notices) + "</p>")
    parts.append('<p style="color:#888;margin-top:16px">제품, 문구만 바뀐 건 메일로 알리지 않습니다. 제목 문구가 바뀐 시점은 기록에 남습니다.'
                 + (" 지금까지의 기록은 첨부한 history HTML 에서 건별로 펼쳐 볼 수 있습니다." if MAIL_ATTACH_HISTORY else "") + '</p></div>')
    return "".join(parts)


def _embed_images(html: str, images: list[tuple[str, Path]]) -> str:
    import base64
    for cid, p in images:
        html = html.replace(f'src="cid:{cid}"', f'src="data:image/jpeg;base64,{base64.b64encode(p.read_bytes()).decode()}"')
    return html


def _load_notices() -> list[dict]:
    return _load_json(NOTICES_JSON).get("notices", [])


def _drop_noticed_events(notices: list[dict]) -> None:
    """정정 대상 건을 기록(_events.json)에서 지운다. 이전 버전 HTML 과 _history.csv 에는 남는다."""
    drop = {(d["start"], d["url"]) for n in notices for d in n.get("drop_events", [])}
    events = _load_events()
    left = [e for e in events if not any((e["start"], u) in drop for u in e["urls"])]
    if len(left) < len(events):
        _save_json(EVENTS_JSON, {"events": left})
        logger.info("🧹 정정한 기록 %d건을 지움", len(events) - len(left))


def _load_events() -> list[dict]:
    return _load_json(EVENTS_JSON).get("events", [])


def _update_events(run_at: str, new: list[dict], open_keys: dict[str, dict], checked: set[str], rebased: set[str],
                   copies: list[dict] = (), moved: set[str] = frozenset()) -> None:
    """새 문제를 기록에 더하고, 더 이상 안 보이는 문제에 끝난 시각을 적는다. 이미 열려 있는 문제는 다시 더하지 않는다
    (메일이 실패해 다음 실행에 '새 문제' 로 또 오는 경우)."""
    events = _load_events()
    for e in events:
        if e["end"] or not any(u in checked for u in e["urls"]):
            continue
        if any(u in rebased for u in e["urls"]):
            e["end"], e["how"] = run_at, "바뀐 상태를 새 기준으로 반영"
        elif all(u in moved for u in e["urls"] if u in checked):
            e["end"], e["how"] = run_at, "다른 URL 로 넘어가 확인 중단"
        elif not any(k in open_keys for k in e["keys"]):
            e["end"], e["how"] = run_at, "복구됨"
    known = {k for e in events if not e["end"] for k in e["keys"]}
    pages, rest = _split_pages([r for r in new if issue_key(r["url"], r) not in known])
    for rows in pages:                  # 한 페이지에서 여러 곳이 바뀐 것은 한 건으로 남긴다
        images, pc = [], rows[0]["page_compare"]
        keep = [issue_key(r["url"], r) for r in rows if r["kind"] not in _GROW_KINDS]
        body = _embed_images(_page_compare_html(rows[0], images, heading=False), images)
        events.append({"start": run_at, "end": "" if keep else run_at, "how": "" if keep else "한 번만 알림",
                       "site": rows[0]["site"], "kind": f"{len(pc['items'])}곳 바뀜", "type": pc["kinds"],
                       "urls": [rows[0]["url"]], "keys": keep, "still": "바뀐 상태 유지", "detail": pc["summary"], "html": body})
    for c in copies:
        events.append({"start": run_at, "end": run_at, "how": "문구 기록", "site": c["site"], "kind": "문구 바뀜",
                       "type": f"{len(c['copy'])}곳", "urls": [c["url"]], "keys": [], "detail": c["detail"], "html": _copy_html(c["copy"])})
    for g in _group_rows(rest):
        images: list[tuple[str, Path]] = []
        body = _embed_images(_compare_html([g], images, heading=False), images)
        once = g["kind"] in _GROW_KINDS
        events.append({"start": run_at, "end": run_at if once else "", "how": "한 번만 알림" if once else "",
                       "site": g["site"], "kind": g["kind"], "type": g["type"], "urls": g["urls"],
                       "keys": [issue_key(u, g) for u in g["urls"]], "detail": g["detail"], "html": body})
    _save_json(EVENTS_JSON, {"events": events})


_HISTORY_CSS = """
:root{--navy:#003D5B;--teal-d:#0B7A75;--line:#E3E7E9;--ink2:#5B666B}
*{box-sizing:border-box}
body{margin:0;background:#F3F5F7;color:#1F2A30;font-family:"Pretendard","Pretendard Variable",-apple-system,"Malgun Gothic",sans-serif;font-size:12.5px}
.top{position:sticky;top:0;z-index:20;background:var(--navy);box-shadow:0 2px 6px rgba(0,0,0,.15)}
.bar1{display:flex;align-items:center;gap:16px;padding:8px 20px 0;color:#fff}
.bar1 h1{margin:0;font-size:15px;font-weight:700;white-space:nowrap}
.bar1 .note{font-size:11px;color:#B9D3DD}
.bar1 .r{margin-left:auto;display:flex;gap:8px}
.bar1 button{border:1px solid #5E8FA3;background:transparent;color:#E6F1F5;border-radius:14px;padding:4px 12px;font:inherit;font-size:11.5px;cursor:pointer;white-space:nowrap}
.bar1 button:hover{background:#0E5373}
.tabs{display:flex;gap:2px;padding:8px 20px 0}
.tab{border:0;background:#0E5373;color:#CFE3EA;padding:8px 14px;border-radius:6px 6px 0 0;font:inherit;cursor:pointer}
.tab:hover{background:#176A8F;color:#fff}
.tab.on{background:#F5F7F8;color:var(--navy);font-weight:700}
.snav{display:flex;flex-wrap:wrap;gap:6px;padding:8px 20px;border-bottom:1px solid var(--line)}
.snav button{font:inherit;font-size:11.5px;color:var(--navy);background:#fff;border:1px solid var(--line);border-radius:14px;padding:4px 10px;cursor:pointer}
.snav button:hover,.snav button.on{background:var(--navy);color:#fff;border-color:var(--navy)}
main{padding:12px 20px 60px;max-width:1240px}
.sheet{display:none}.sheet.on{display:block}
.card{background:#fff;border:1px solid #E8ECEF;border-radius:10px;box-shadow:0 1px 3px rgba(16,40,60,.06);margin-bottom:12px;overflow-x:auto}
.kpis{display:flex;gap:12px;flex-wrap:wrap;padding:12px 16px}
.kpi{background:#F5F8FA;border:1px solid var(--line);border-top-color:#C3D0D7;padding:6px 14px 8px;min-width:130px;text-align:center}
.kpi span{display:block;color:var(--ink2);font-size:11.5px;font-weight:700}.kpi b{font-size:19px;color:#1B2A4A}
summary{cursor:pointer;padding:10px 14px;display:flex;flex-wrap:wrap;gap:6px 12px;align-items:center;list-style:none}
summary::-webkit-details-marker{display:none}
summary::before{content:"▸";color:var(--navy);font-size:15px;line-height:1}
details[open]>summary::before{content:"▾"}
details[open]>summary{background:#E4EEF3;border-bottom:2px solid var(--navy)}
summary:hover{background:#F2F6F8}
summary b{color:var(--navy)}
code{font-family:inherit;color:var(--ink2)}
.st{margin-left:auto;border-radius:12px;padding:2px 10px;font-size:11.5px;background:#EEF1F3;color:var(--ink2)}
.st.on{background:#DCEAF1;color:var(--navy);font-weight:700}
.st.bad{background:#FBEAEA;color:#C0504D;font-weight:700}
.b{padding:8px 16px 16px;line-height:1.55}
a{color:#0B6E8A;text-decoration:none}a:hover{text-decoration:underline}
.b table,.ap{border-collapse:collapse;border:0}
.b td,.b th,.ap td,.ap th{border:1px solid var(--line);padding:6px 9px;text-align:left;vertical-align:top}
.b th,.ap th{background:#1B2A4A;color:#fff;font-weight:700}
.b tr[style]{background:none !important}
.b img{border:1px solid var(--line) !important;border-radius:4px;max-width:100%}
.ap{width:100%;font-variant-numeric:tabular-nums}.ap td{vertical-align:middle}
.ap tr:hover td{background:#F7F9FA}.ap tr.no td{color:#8A9599;background:#F7F8F9}
.txt{color:var(--ink2);padding:0 2px 8px;margin:0}
"""
_HISTORY_JS = """
const all=(q,f)=>document.querySelectorAll(q).forEach(f);
all('.tab',t=>t.onclick=()=>{all('.tab',x=>x.classList.toggle('on',x===t));all('.sheet',x=>x.classList.toggle('on',x.id===t.dataset.t))});
all('.snav button',c=>c.onclick=()=>{all('.snav button',x=>x.classList.toggle('on',x===c));
  all('[data-site]',x=>x.style.display=(!c.dataset.s||x.dataset.site===c.dataset.s)?'':'none')});
document.getElementById('op').onclick=()=>all('details',d=>d.open=true);
document.getElementById('cl').onclick=()=>all('details',d=>d.open=false);
"""


def _state_class(kinds: list[str]) -> str:
    """빨강은 페이지 자체가 이상할 때만. 일부 컴포넌트의 변화는 사실 기록이라 남색."""
    return " bad" if any(k in ("열기 실패", "대부분 사라짐") for k in kinds) else (" on" if kinds else "")


def _appendix_rows() -> list[dict]:
    """확인 대상 site, URL 과 마지막 확인 결과 (_history.csv 의 마지막 실행)."""
    import csv
    last: dict[str, dict] = {}
    p = OUTPUT_DIR / HISTORY_CSV
    if p.exists():
        with p.open(encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                cur = last.get(r["url"])
                if cur and cur["run_at"] == r["run_at"]:
                    cur["kinds"].append(r["kind"])
                else:
                    last[r["url"]] = {"run_at": r["run_at"], "n": r["components"], "kinds": [r["kind"]], "detail": r["detail"]}
    base = _load_json(BASELINE_JSON)
    extra = {u for _, u in EXTRA_URLS}
    rows = [{"site": s, "url": u, "group": EXTRA_LABEL if u in extra else TARGET_LABEL,
             "since": base.get(u, {}).get("since", ""), **last.get(u, {"run_at": "", "n": "", "kinds": []})}
            for s, u in load_targets(None)]
    have = {r["site"] for r in rows}
    rows += [{"site": s, "url": "", "group": TARGET_LABEL, "since": "", "run_at": "", "n": "", "kinds": []}
             for s in TARGET_SITES if s not in have]
    return sorted(rows, key=lambda r: (r["group"] != TARGET_LABEL, not r["url"], r["site"], r["url"]))


def _next_history_path() -> tuple[Path, str]:
    """history_<태그>_<YYMMDD>_vN.html. N 은 그날 만든 순서 (날마다 v1 부터)."""
    d = OUTPUT_DIR / HISTORY_SUBDIR
    d.mkdir(parents=True, exist_ok=True)
    head = f"history_{CAMPAIGN_TAG}_{datetime.now():%y%m%d}_v"
    n = 1 + max([int(m.group(1)) for f in d.glob(head + "*.html") if (m := re.search(r"_v(\d+)$", f.stem))], default=0)
    return d / f"{head}{n}.html", f"v{n}"


def publish_history(src: Path) -> None:
    """기록 HTML 을 공유 폴더에 두고, 거기 있던 이전 버전은 old 로 옮긴다. 이 도구가 만든 이름(history_<태그>_*.html)만 건드린다."""
    if not HISTORY_PUBLISH_DIR:
        return
    if not HISTORY_PUBLISH_DIR.is_dir():
        logger.warning("⚠️ 기록 HTML 을 둘 폴더가 없습니다: %s", HISTORY_PUBLISH_DIR)
        return
    # 새 파일을 먼저 두고 나서 옮긴다 (중간에 실패해도 최신본은 남는다)
    shutil.copy2(src, HISTORY_PUBLISH_DIR / src.name)
    old = HISTORY_PUBLISH_DIR / HISTORY_OLD_SUBDIR
    for p in HISTORY_PUBLISH_DIR.glob(f"history_{CAMPAIGN_TAG}_*.html"):
        if p.name == src.name:
            continue
        try:
            old.mkdir(exist_ok=True)
            p.replace(old / p.name)
        except OSError as e:                # 누가 열어 두었으면 다음 실행 때 옮긴다
            logger.warning("⚠️ 이전 기록 HTML 을 old 로 못 옮김: %s (%s)", p.name, e)
    logger.info("📄 기록 HTML 저장: %s", HISTORY_PUBLISH_DIR / src.name)


def build_history_html(path: Path | None = None) -> Path | None:
    """기록 전체(건별로 접고 펼침, 최신이 위)와 확인 대상 URL 목록을 HTML 하나로 만든다. path 를 주면 버전 없이 거기에 쓴다."""
    import html as _h
    esc = _h.escape
    events = sorted(_load_events(), key=lambda e: e["start"], reverse=True)
    targets = _appendix_rows()
    left, items = HISTORY_MAX_MB * 1024 * 1024, []
    for i, e in enumerate(events):
        body = e["html"]
        if len(body) > left:
            body = re.sub(r"<img [^>]*>", '<span style="color:#999">(이미지 생략 - 파일 크기 제한)</span>', body)
        left -= len(body)
        state = f'{e["how"]} {e["end"]}' if e["end"] and e["end"] != e["start"] else (e["how"] or e.get("still") or _STILL_LABEL.get(e["kind"], f'현재도 {_kind_name(e["kind"])}'))
        many = len(e["urls"]) > 1
        items.append(f'<details class="card" data-site="{esc(e["site"])}"{" open" if i == 0 else ""}><summary>'
                     f'<b>{esc(e["start"])}</b><b>{esc(e["site"].upper())}</b><span>{esc(_kind_name(e["kind"]))}</span>'
                     f'<code>{esc(e["type"])}</code>' + (f'<span>{len(e["urls"])}개 페이지</span>' if many else "")
                     + f'<span class="st{"" if e["end"] else _state_class([e["kind"]])}">{esc(state)}</span></summary>'
                     f'<div class="b"><p>{esc(e["detail"])}</p>'
                     + ("" if many and PAGE_GRID_MARK in body else f"<p>{_pages_html(e)}</p>") + f"{body}</div></details>")
    ap = []
    for r in targets:
        bad = [k for k in r["kinds"] if k != "정상"]
        # 페이지가 아니라 그 안의 컴포넌트 이야기임이 보이게 적는다
        state = ", ".join(k if k in ("열기 실패", "대부분 사라짐") else f"{_kind_name(k)} {bad.count(k)}곳"
                          for k in dict.fromkeys(bad)) if bad else ("정상" if r["kinds"] else ("URL 없음" if not r["url"] else "확인 전"))
        if MOVED_KIND in bad:
            state = f"다른 URL 로 이동, 비교 안 함: {r['detail']}"
        ap.append(f'<tr data-site="{esc(r["site"])}"{"" if r["url"] else " class=no"}><td>{esc(r["group"])}</td><td><b>{esc(r["site"].upper())}</b></td>'
                  + (f'<td><a href="{esc(r["url"])}">{esc(r["url"])}</a></td>' if r["url"] else "<td>일정 워크북에 URL 없음</td>")
                  + f'<td>{esc(r["since"])}</td><td>{esc(r["run_at"])}</td><td>{esc(str(r["n"]))}</td>'
                  f'<td><span class="st{_state_class(bad)}" style="margin:0">{esc(state)}</span></td></tr>')
    n_url = sum(bool(r["url"]) for r in targets)
    n_site = len({r["site"] for r in targets if r["url"]})
    n_void = sum(e["kind"] == VOID_KIND for e in events)
    kpi = [("기록", f"{len(events) - n_void}건" + (f" (오탐 {n_void})" if n_void else "")), ("현재도 없거나 비어 있음", f"{sum(not e['end'] for e in events)}건"),
           ("클릭 데이터 끊김", f"{sum('클릭 데이터 끊김)' in e['detail'] for e in events)}건"),
           ("확인 대상", f"{n_site}개 site, {n_url}개 URL")]
    sites = sorted({e["site"] for e in events} | {r["site"] for r in targets})
    title = f"{CAMPAIGN_TAG} 컴포넌트 변화 기록"
    p, ver = (path, "미리보기") if path else _next_history_path()
    p.write_text(
        f'<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><title>{esc(title)} {datetime.now():%y%m%d} {ver}</title><style>{_HISTORY_CSS}</style></head><body>'
        f'<div class="top"><div class="bar1"><h1>{esc(title)}</h1><span class="note"><b>{datetime.now():%Y-%m-%d} {ver}</b>, {datetime.now():%H:%M} 생성</span>'
        '<span class="r"><button id="op">모두 펼치기</button><button id="cl">모두 접기</button></span></div>'
        '<div class="tabs"><button class="tab on" data-t="his">HISTORY</button><button class="tab" data-t="apx">APPENDIX</button></div></div>'
        '<div class="snav"><button class="on" data-s="">전체</button>'
        + "".join(f'<button data-s="{esc(s)}">{esc(s.upper())}</button>' for s in sites) + '</div><main><div class="sheet on" id="his">'
        '<div class="card kpis">' + "".join(f'<div class="kpi"><span>{a}</span><b>{b}</b></div>' for a, b in kpi) + '</div>'
        '<p class="txt">시각 = 처음 확인된 실행 시각. 실제 변경은 그 직전 실행과의 사이</p>' + "".join(items)
        + '</div><div class="sheet" id="apx"><p class="txt">확인 대상 site, URL 과 마지막 확인 결과. "영역 없어짐, 영역이 비어 있음 N곳" = 페이지는 열리고 그 안의 일부 영역만 바뀐 상태. 페이지가 안 열리면 "열기 실패"</p>'
        '<div class="card"><table class="ap"><tr><th>구분</th><th>Site</th><th>URL</th><th>기준 저장</th><th>마지막 확인</th><th>컴포넌트 수</th><th>상태</th></tr>'
        + "".join(ap) + f"</table></div></div></main><script>{_HISTORY_JS}</script></body></html>", encoding="utf-8")
    return p


def send_mail(new: list[dict], recovered: list[dict], subject_tag: str = "") -> str:
    """보낸 메일 제목을 돌려준다. 실패하면 빈 문자열."""
    try:
        outlook = _outlook_app()
        ns = outlook.GetNamespace("MAPI")
        mail = outlook.CreateItem(_OL_MAIL_ITEM)
        mail.To = MAIL_TO.strip() or _self_address(ns)
        pages, rest = _split_pages(new)
        g_new, g_rec = _group_rows(rest), _group_rows(recovered)
        # 제목: site 별로 무엇이 바뀌었는지. 예) AU 11곳 바뀜, IN 비어 있음
        head = [f"{p[0]['site'].upper()} {len(p[0]['page_compare']['items'])}곳 바뀜" for p in pages]
        for rows, tail in ((g_new, ""), (g_rec, " 복구")):
            by: dict[tuple[str, str], int] = {}
            for g in rows:
                by[(g["site"].upper(), g["kind"])] = by.get((g["site"].upper(), g["kind"]), 0) + 1
            head += [f"{site} {_kind_name(kind)}{f' {n}건' if n > 1 else ''}{tail}" for (site, kind), n in by.items()]
        if len(head) > MAIL_SUBJECT_MAX:
            head = head[:MAIL_SUBJECT_MAX] + [f"외 {len(head) - MAIL_SUBJECT_MAX}건"]
        # 묶인 건은 첫 페이지 캡처 1장만 첨부한다
        shots: list[Path] = []
        for g in _group_rows([p[0] for p in pages]) + g_new:
            if g["page_shots"] and Path(g["page_shots"][0]) not in shots:
                shots.append(Path(g["page_shots"][0]))
        subject = (f"{MAIL_SUBJECT_PREFIX}{subject_tag} {', '.join(head)} ({datetime.now():%m/%d})")
        mail.Subject = subject
        images: list[tuple[str, Path]] = []
        notices = _load_notices()
        mail.HTMLBody = _mail_html(new, recovered, images, notices)
        _drop_noticed_events(notices)       # 아래에서 만드는 기록 HTML 에 안 들어가게
        for cid, path in images:
            inline = mail.Attachments.Add(str(path))
            inline.PropertyAccessor.SetProperty(_MAPI_ATTACH_CONTENT_ID, cid)
        if MAIL_ATTACH_HISTORY:
            try:
                hp = build_history_html()
                if hp:
                    mail.Attachments.Add(str(hp))
                    publish_history(hp)
            except Exception as e:          # 기록 첨부가 안 돼도 알림은 보낸다
                logger.warning("⚠️ 기록 HTML 첨부 실패: %s", e)
        if MAIL_ATTACH_SHOTS:
            for s in shots:
                if s.exists():
                    mail.Attachments.Add(str(s))
        mail.Send()
        if notices:
            _save_json(NOTICES_JSON, {"notices": []})
        # Send() 뒤에는 mail 객체를 읽지 않는다 (보낸편지함으로 옮겨져 '항목이 삭제되었거나 옮겨졌습니다' 가 난다)
        logger.info("📧 메일 발송: %s", subject)
        return subject
    except Exception as e:
        logger.warning("⚠️ 메일 발송 실패: %s", str(e).splitlines()[0][:200] if str(e) else type(e).__name__)
        return ""


def move_alert_mails(wait_sec: int = 0, subject: str = "") -> int:
    """받은편지함의 알림 메일(제목이 MAIL_SUBJECT_PREFIX 로 시작)을 MAIL_MOVE_TO_FOLDER 로 옮긴다.
    subject = 방금 보낸 메일 제목. 이 메일이 도착해 옮길 때까지 wait_sec 만큼 기다린다
    (지난 알림이 받은편지함에 남아 있어도 그것만 옮기고 끝내지 않는다)."""
    names = [n.strip() for n in MAIL_MOVE_TO_FOLDER.split("/") if n.strip()]
    if not names:
        return 0
    try:
        ns = _outlook_app().GetNamespace("MAPI")
        inbox = ns.GetDefaultFolder(_OL_FOLDER_INBOX)
        target = inbox
        for name in names:
            try:
                target = target.Folders.Item(name)
            except Exception:
                target = target.Folders.Add(name)
        deadline = time.monotonic() + max(0, wait_sec)
        moved, arrived = 0, not subject
        while True:
            items = inbox.Items
            items.Sort("[ReceivedTime]", True)
            found = []
            item = items.GetFirst()
            for _ in range(_MAIL_MOVE_SCAN_LIMIT):
                if item is None:
                    break
                try:
                    if str(item.Subject or "").startswith(MAIL_SUBJECT_PREFIX):
                        found.append(item)
                except Exception:
                    pass
                item = items.GetNext()
            for item in found:          # 다 찾은 뒤에 옮긴다 (도는 중에 옮기면 순서가 틀어진다)
                arrived = arrived or str(item.Subject or "") == subject
                item.Move(target)
                moved += 1
            if arrived or time.monotonic() >= deadline:
                break
            time.sleep(_MAIL_MOVE_POLL_SEC)
        if moved:
            logger.info("📁 알림 메일 %d통을 '%s' 폴더로 옮김", moved, "/".join(names))
        if not arrived:
            logger.info("⏳ 방금 보낸 메일이 %d초 안에 도착하지 않아 다음 실행 때 옮김", wait_sec)
        return moved
    except Exception as e:
        logger.warning("⚠️ 알림 메일 폴더 이동 실패: %s", str(e).splitlines()[0][:200] if str(e) else type(e).__name__)
        return 0


# ─── 실행 ──────────────────────────────────────────────────────────

def check_one(browser, site: str, url: str, base: list[dict] | None, stamp: str,
              slots: dict | None = None, expect: str = "") -> dict:
    res = {"site": site, "url": url, "now": None, "issues": [], "shot": None, "error": "", "moved": "", "final": ""}
    seen: dict = {}
    # 기준 캡처가 없는 컴포넌트가 있으면 이번에 컴포넌트마다 찍어 둔다 (기준 첫 저장, 기능 추가 직후 1회)
    need_comp_shots = COMP_SHOTS and (base is None or any("shot" not in c for c in base))
    ukey = _url_key(url)
    last = OUTPUT_DIR / LAST_PAGE_SUBDIR / f"{ukey}.jpg"
    fresh, fresh_comps = last.with_name(f"{ukey}_new.jpg"), None
    fresh.unlink(missing_ok=True)
    try:
        now = _open_and_read(browser, url, fresh,
                             comp_dir=OUTPUT_DIR / BASELINE_SHOT_SUBDIR / ukey if need_comp_shots else None,
                             comp_prefix=stamp, site=site, slots=slots, expect=expect, seen=seen)
    except PageMoved as e:
        res["moved"] = str(e)
        return res
    except Exception as e:
        now, res["error"] = [], str(e).splitlines()[0][:150]
    fresh_comps, res["final"] = now, seen.get("final", "")
    issues = compare(base, now) if base is not None else ([] if now else
                                                         [{"kind": "열기 실패", "type": "-", "n": 0, "detail": res["error"] or "컴포넌트 0개"}])
    if issues:
        # 한 번 더 열어 두 번 다 보이는 문제만 남긴다 (+ 전체 캡처, 지금 컴포넌트 캡처)
        shot = OUTPUT_DIR / SHOT_SUBDIR / f"{CAMPAIGN_TAG}_{site}_{stamp}_{ukey[:4]}.jpg"
        try:
            now2 = _open_and_read(browser, url, shot, comp_dir=OUTPUT_DIR / SHOT_SUBDIR / f"{stamp}_{ukey}",
                                  comp_prefix=site, expect=expect)
            res["error"] = ""
        except PageMoved as e:
            fresh.unlink(missing_ok=True)
            res["moved"] = str(e)
            return res
        except Exception as e:
            now2, res["error"] = [], str(e).splitlines()[0][:150]
        issues2 = compare(base, now2) if base is not None else ([] if now2 else issues)
        keys1 = {issue_key(url, i) for i in issues}
        # 두 번째 결과를 쓴다 (지금 컴포넌트 캡처가 여기에만 있다)
        issues = [i for i in issues2 if issue_key(url, i) in keys1]
        if len(now2) > len(now):
            now = now2
        res["shot"] = shot if issues and shot.exists() else None
        if now2 and shot.exists():
            fresh.write_bytes(shot.read_bytes())
            fresh_comps = now2
    if res["error"]:
        for i in issues:
            if i["kind"] == "열기 실패":
                i["detail"] = res["error"]
    res["now"], res["issues"] = now, issues
    broken = not fresh_comps or any(i["kind"] in ("열기 실패", "대부분 사라짐") for i in issues)
    if base is not None and not broken:
        try:
            _add_page_changes(res, base, fresh_comps, last, fresh, OUTPUT_DIR / SHOT_SUBDIR / f"{stamp}_{ukey}")
        except Exception as e:                  # 전체 비교가 안 돼도 건별로 알린다
            logger.warning("⚠️ 전체 페이지 비교 실패 %s: %s", url, e)
    if issues and COMP_SHOTS and not broken:
        try:
            _add_context_shots(issues, last, fresh, OUTPUT_DIR / SHOT_SUBDIR / f"{stamp}_{ukey}")
        except Exception as e:                  # 캡처를 못 붙여도 알림은 보낸다
            logger.warning("⚠️ 비교 캡처 붙이기 실패 %s: %s", url, e)
    for i in issues:
        i.pop("_was", None)
        i.pop("_now", None)
        i.pop("_spot", None)
    if fresh.exists():
        if broken:
            fresh.unlink()
        else:
            _save_last_page(last, fresh, fresh_comps)
    return res


def launch_page_capture(urls: list[str]) -> None:
    """바뀐 페이지를 페이지 캡처 스크립트로 바로 저장한다. 기다리지 않는다 (캡처 쪽이 이 실행이 끝난 뒤 시작한다)."""
    if not urls or CAPTURE_PY is None:
        return
    if not CAPTURE_PY.exists():
        logger.warning("⚠️ 페이지 캡처 스크립트가 없음: %s", CAPTURE_PY)
        return
    import subprocess
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    try:
        with open(OUTPUT_DIR / CAPTURE_LOG, "w", encoding="utf-8") as f:
            p = subprocess.Popen([sys.executable, "-X", "utf8", str(CAPTURE_PY), "--only-urls", *urls], cwd=str(CAPTURE_PY.parent),
                                 stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT, creationflags=flags)
        logger.info("📸 바뀐 페이지 %d개 페이지 캡처 시작 (PID %d): %s", len(urls), p.pid, ", ".join(urls))
    except Exception as e:
        logger.warning("⚠️ 페이지 캡처를 띄우지 못함: %s", e)


def run(sites_filter: list[str] | None, mail: bool, rebaseline: str | None, resend: str | None = None) -> int:
    from playwright.sync_api import sync_playwright

    targets = load_targets(sites_filter)
    if not targets:
        logger.info("대상 URL 이 없습니다.")
        return 0
    baseline = _load_json(BASELINE_JSON)
    alerts = _load_json(ALERT_STATE_JSON)
    slots = _load_json(TAG_SLOTS_JSON)
    if resend:
        # 이미 알린 문제를 '새 문제' 로 다시 다뤄 한 번 더 보낸다 (아직 문제가 남아 있을 때만 메일이 간다)
        rs = resend.lower()
        n0 = len(alerts)
        alerts = {k: v for k, v in alerts.items() if not (v.get("site") == rs or rs in str(v.get("url", "")).lower())}
        logger.info("🔁 재발송: 알림 기록 %d건을 지우고 다시 확인", n0 - len(alerts))
    stamp = datetime.now().strftime("%y%m%d_%H%M")
    run_at = datetime.now().strftime("%Y-%m-%d %H:%M")
    logger.info("🔎 대상 %d개 페이지 (%s)", len(targets), ", ".join(sorted({s for s, _ in targets})))

    def worker(chunk: list[tuple[str, str]]) -> list[dict]:
        out = []
        with sync_playwright() as p:
            kw = {"headless": BROWSER_HEADLESS}
            if BROWSER_CHANNEL:
                kw["channel"] = BROWSER_CHANNEL
            browser = p.chromium.launch(**kw)
            try:
                for site, url in chunk:
                    re_base = bool(rebaseline) and (rebaseline.lower() == site or rebaseline.lower() in url.lower())
                    prev = baseline.get(url, {})
                    # reset = 넘어간 페이지가 섞여 못 쓰는 기준. 원래 URL 로 돌아오면 그때 상태로 다시 잡는다
                    base = None if re_base or prev.get("reset") else prev.get("components")
                    r = check_one(browser, site, url, base, stamp, slots, expect="" if re_base else prev.get("final") or url)
                    r["rebaselined"] = re_base
                    out.append(r)
                    if r["moved"]:
                        logger.info("↪️ %s %s: 다른 URL 로 넘어가 비교하지 않음 → %s", site, url, r["moved"])
                        continue
                    logger.info("%s %s %s: 컴포넌트 %d개%s", "⚠️" if r["issues"] else "✅", site, url,
                                len(r["now"] or []), ", " + "; ".join(f"{i['kind']} {i['type']}" for i in r["issues"]) if r["issues"] else "")
            finally:
                browser.close()
        return out

    chunks = [targets[i::MAX_WORKERS] for i in range(MAX_WORKERS)]
    results: list[dict] = []
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
        for part in ex.map(worker, [c for c in chunks if c]):
            results.extend(part)

    _save_json(TAG_SLOTS_JSON, slots)
    new, still, hist, copies = [], [], [], []
    open_keys: dict[str, dict] = {}
    for r in results:
        url = r["url"]
        if r["moved"]:
            hist.append([run_at, r["site"], url, "", MOVED_KIND, "", "", r["moved"]])
            continue
        if r["now"]:
            prev = baseline.get(url)
            if prev is None or prev.get("reset") or r["rebaselined"]:
                baseline[url] = {"site": r["site"], "since": run_at, "components": r["now"]}
                if r["final"] and not _same_page(url, r["final"]):
                    baseline[url]["final"] = r["final"]     # 넘어간 페이지를 기준으로 받은 경우. 다음부터 이 URL 과 비교한다
                logger.info("📌 기준 저장: %s %s (%d개)", r["site"], url, len(r["now"]))
            else:
                prev["components"] = merge_baseline(prev["components"], r["now"], any(i["kind"] == "교체" for i in r["issues"]))
                prev["checked"] = run_at
        for it in r["issues"]:
            k = issue_key(url, it)
            row = {"site": r["site"], "url": url, **it, "page_shot": str(r["shot"]) if r["shot"] else ""}
            open_keys[k] = row
            (still if k in alerts else new).append(row)
            hist.append([run_at, r["site"], url, str(len(r["now"] or [])), it["kind"], it["type"], str(it["n"]),
                         ". ".join(x for x in (it["detail"], _shift_text(it.get("shift") or [])) if x)])
        if r.get("copy"):
            text = _copy_text(r["copy"])
            hist.append([run_at, r["site"], url, str(len(r["now"] or [])), "문구 바뀜", "", str(len(r["copy"])), text])
            if not any(i.get("page_compare") for i in r["issues"]):     # 전체 비교에 들어간 것은 그 기록에 있다
                copies.append({"site": r["site"], "url": url, "copy": r["copy"], "detail": text})
            logger.info("✏️ %s %s: %s", r["site"], url, text[:200])
        if not r["issues"]:
            hist.append([run_at, r["site"], url, str(len(r["now"] or [])), "정상", "", "", ""])
    target_urls = {u for _, u in targets}
    # 기준을 다시 잡은 페이지의 열린 알림은 '복구됨' 으로 알리지 않고 지운다 (의도된 변경으로 받아들인 것)
    rebased = {r["url"] for r in results if r["rebaselined"] and r["now"]}
    alerts = {k: v for k, v in alerts.items() if v.get("url") not in rebased}
    # 다른 URL 로 넘어간 페이지의 열린 알림도 복구가 아니므로 알리지 않고 지운다
    moved = {r["url"] for r in results if r["moved"]}
    alerts = {k: v for k, v in alerts.items() if v.get("url") not in moved}
    recovered = [v for k, v in alerts.items() if k not in open_keys and v.get("url") in target_urls]

    _append_history(hist)               # 메일에 붙는 기록 HTML 이 이번 결과까지 읽도록 먼저 쓴다
    before = _load_events()
    try:
        _update_events(run_at, new, open_keys, {r["url"] for r in results}, rebased, copies, moved)
    except Exception as e:
        logger.warning("⚠️ 기록 갱신 실패: %s", e)
    sent = ""
    if mail and MAIL_ON_ISSUE and (new or recovered):
        sent = send_mail(new, recovered, "[재발송]" if resend else "")
    if HISTORY_PUBLISH_DIR and not sent and _load_events() != before:
        # 메일 없이 기록만 바뀐 날(문구 변화 등)에도 공유 폴더에는 최신본을 둔다
        try:
            publish_history(build_history_html())
        except Exception as e:
            logger.warning("⚠️ 기록 HTML 저장 실패: %s", e)
    if mail and MAIL_ON_ISSUE:
        # 보낸 직후에는 도착을 기다려 옮기고, 보낸 게 없어도 지난 실행에서 못 옮긴 메일이 있으면 옮긴다
        move_alert_mails(MAIL_MOVE_WAIT_SEC if sent else 0, sent)
    if sent or not mail or not MAIL_ON_ISSUE:
        # 보낸 것만 '알림 완료' 로 남긴다. 메일이 실패하면 다음 실행 때 다시 보낸다
        alerts = {k: v for k, v in alerts.items() if k in open_keys or v.get("url") not in target_urls}
        for row in new:
            if row["kind"] in _GROW_KINDS:
                continue            # 바로 기준에 들어가므로 남기면 다음 실행에 '복구됨' 이 된다
            alerts[issue_key(row["url"], row)] = {**{k: v for k, v in row.items() if k != "page_compare"}, "first_seen": run_at}
    _save_json(BASELINE_JSON, baseline)
    _prune_baseline_shots(baseline)
    _save_json(ALERT_STATE_JSON, alerts)
    if mail:                            # --no-mail 확인 실행에서는 띄우지 않는다
        changed = [r["url"] for r in new if r["kind"] not in CAPTURE_SKIP_KINDS] + [r["url"] for r in results if r.get("copy")]
        launch_page_capture([u for u in dict.fromkeys(changed) if u not in moved])
    logger.info("✅ 완료: 페이지 %d, 새 문제 %d, 계속 %d, 복구 %d%s", len(results), len(new), len(still),
                len(recovered), ", 메일 보냄" if sent else "")
    return 0


def _setup_logging() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    handlers: list[logging.Handler] = [logging.FileHandler(OUTPUT_DIR / RUN_LOG, mode="w", encoding="utf-8")]
    if sys.stderr is not None:
        try:
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
        handlers.append(logging.StreamHandler())
    logging.basicConfig(level=logging.INFO, format="[%(asctime)s] %(message)s", datefmt="%Y-%m-%d %H:%M:%S",
                        handlers=handlers)


def main() -> None:
    ap = argparse.ArgumentParser(description="캠페인 페이지 컴포넌트가 사라지거나 비면 알린다.")
    ap.add_argument("--sites", help="쉼표 구분 site (예: uk,au). 미지정 시 TARGET_SITES")
    ap.add_argument("--no-mail", action="store_true", help="메일 없이 결과만")
    ap.add_argument("--rebaseline", help="이 site 또는 URL 일부의 기준을 지금 상태로 다시 잡는다")
    ap.add_argument("--resend", help="이 site 또는 URL 일부의 남아 있는 문제를 다시 보낸다 (제목에 [재발송])")
    ap.add_argument("--list", action="store_true", help="대상 URL 만 출력")
    a = ap.parse_args()
    _setup_logging()
    sites = [s.strip().lower() for s in a.sites.split(",")] if a.sites else None
    if a.list:
        for s, u in load_targets(sites):
            print(s, u)
        return
    started = time.monotonic()
    code = run(sites, mail=not a.no_mail, rebaseline=a.rebaseline, resend=a.resend)
    logger.info("⏱️ 총 %d초", round(time.monotonic() - started))
    raise SystemExit(code)


if __name__ == "__main__":
    main()
