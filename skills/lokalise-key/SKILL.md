---
name: lokalise-key
description: >
  오늘의집 앱 네이티브 화면 문구의 Lokalise 키를 이름 규칙에 맞춰 제안하고, 확인을 받은 뒤 Lokalise API로 등록하고,
  등록 결과를 다시 조회해 확인하는 스킬. 피그마 Lokalise Keys 표기까지 맞춘다.
  "로컬라이즈 키 등록", "로컬라이즈 키 값", "Lokalise 키", "로칼라이즈 키 만들어줘", "키 값 등록해줘",
  "번역 키 등록" 같은 요청에 사용. 웹뷰 화면 문구는 키 대상이 아니다.
---

# Lokalise 키 등록

앱 네이티브 화면에 들어가는 문구를 Lokalise(Unified Ohouse 프로젝트)에 키로 등록한다.
브라우저 대신 `scripts/lokalise_key.py`(공식 API v2)를 쓴다.

## 0. 준비 (처음 한 번)

- 토큰은 사용자가 직접 발급하고 저장한다. Claude는 토큰 값을 묻지도, 받지도, 입력하지도 않는다.
  - 발급: Lokalise 웹 > 오른쪽 아래 프로필 > Profile settings > API tokens > Generate new token (Read and write)
  - 저장 (사용자가 터미널에서 직접 실행, 토큰을 붙여넣으라는 프롬프트가 뜸):

    ```bash
    security add-generic-password -a "$USER" -s lokalise-api-token -w
    ```

- 확인: `python3 <스킬 폴더>/scripts/lokalise_key.py check`. 프로젝트 이름이 나오면 준비 끝
- 토큰이 없다는 오류가 나면 위 저장 절차를 안내하고 멈춘다. 브라우저 등록으로 바꾸지 않는다(사용자가 요청할 때만)

## 1. 대상 정하기

- 키가 필요한 것은 **앱 네이티브 화면** 문구뿐이다. 웹뷰 화면(마이페이지 웹뷰, 선물받기 페이지 등) 문구는 키를 만들지 않는다
- 네이티브인지 모르면 추측하지 말고 과업 기록(결정, 킥오프 메모)을 찾고, 없으면 사용자에게 묻는다
- 문구는 피그마의 확정 텍스트를 그대로 쓴다. 띄어쓰기, 마침표까지 원문 그대로
- 기술 규칙(String ID 규칙 문서 04절): 줄바꿈 자리는 `\n`, 변수 자리는 `[%s]`. 한 텍스트 박스 안에 폰트가 다른 구간이 있으면 폰트 기준으로 키를 쪼개 끝에 `_FONTDIV_1`, `_FONTDIV_2`…를 붙이고, 각 키 설명에 원문 전체를 넣는다
### 피그마 링크로 요청받았을 때

1. 링크의 노드 하나만 읽는다. 섹션이나 페이지 링크면 화면 프레임 목록을 보여주고 어느 화면인지 묻는다. 페이지 전체를 통째로 읽지 않는다
2. 화면 프레임 안 TEXT 노드만 모은다. 아래는 문구 후보에서 뺀다
   - 화면 프레임 밖 캔버스 텍스트(핸드오프 주석, 번호 마커, 섹션 제목)
   - 이름에 `Lokalise Keys`, `주석`, `Annotation`, `Note`가 들어간 레이어와 그 안의 텍스트
   - 숨김 레이어, 상태 바와 홈 인디케이터 같은 시스템 UI, 상품명과 가격처럼 서버에서 오는 값(예시 데이터)
3. 남은 문구마다 `similar`로 이미 저장된 문구인지 본다. `same_page`, `same_common`에 걸리면 기존 키 재사용으로 분류한다
4. 나머지 중 바뀐 문구만 새 키 후보로 올린다. 바뀌었는지는 과업 기록(PRD, 결정 기록)이나 피그마의 AS-IS 프레임과 비교해서 가리고, 가릴 수 없으면 후보 목록에 "확인 필요"로 표시한다
5. 네이티브인지는 과업 기록을 먼저 보고, 없으면 화면 단위로 한 번만 묻는다
6. 3단계 확인 때 표 하나로 보여준다: 문구, 분류(새 키 / 기존 키 재사용 / 제외와 이유), 제안 키 이름. 사용자가 고른 것만 등록한다

- 플랫폼은 기본으로 iOS, Android, Web, Other 네 개 모두 넣는다(팀에서 해 오던 방식, 스크립트 기본값). 네이티브 문구여도 빼지 않는다
- 플랫폼별 동작이 달라 한쪽에는 문구가 아예 없을 때(예: iOS만 알럿, Android는 기존 문구)만 사용자에게 확인하고 `--platform`을 줄인다

## 2. 이름 정하기

정본: 노션 [String ID 규칙 문서](https://app.notion.com/p/2caa597878a0803589aed9128cd382d6) (Integrated String Management, 루시 작성). 규칙이 헷갈리면 이 문서를 다시 읽는다.

형식: `{PageID}__{프로젝트(선택)}__{모듈}__{컴포넌트}__{오브젝트}`, 대문자와 밑줄 두 개.

- **PageID**: Log Center의 page id와 같게 쓴다. 특정 페이지에 속하지 않거나 여러 페이지 공통이면 `COMMON__`
- **프로젝트(선택)**: 일시적으로 쓰는 키 구분용(예: 블랙프라이데이 `BLF`). 상시 문구에는 넣지 않는다
- **모듈**: 페이지 안 기능 단위(랭킹, 검색 필터, 카테고리 등). 바텀시트, 다이얼로그, 스낵바, CautionBox, 툴팁은 안에 다른 요소가 들어가므로 컴포넌트가 아니라 모듈로 쓴다
- **컴포넌트**: 기능 기준 이름, 아래 중에서 고른다. 커스텀 컴포넌트도 기능이 같으면 이 이름을 쓴다
  - BADGE, BUTTON, CTA_BUTTON, CHECKBOX, CHIP, DROPDOWN, HELP_TEXT, INDICATOR, INPUT, RADIO_BUTTON, SEARCH_FIELD, SWITCH, TAB, TITLE, SUBTITLE, BODY, SELECTIONCARD
  - 컴포넌트 요소가 없는 글자는 TITLE, SUBTITLE, BODY
- **오브젝트**: 키를 유일하게 만드는 마지막 칸, 컴포넌트에 따라 정해진다
  - 고칠 일이 없는 짧은 문구(Badge, 일반 Button, Checkbox, Chip, Radio Button, Dropdown, Switch, Tab): 핵심 단어의 영어 명사형, 한두 단어
  - 자주 고칠 문구(Help Text, Input, Search Field, Tooltip, CTA Button): `TEXT`
  - 컴포넌트가 TITLE, SUBTITLE, BODY, TEXT면 오브젝트를 붙이지 않는다
- **태그**: PageID를 태그로 붙인다. 글로벌 번역 요청 키는 `GLB`도 붙는다
- **재사용**: 일반 키는 PageID와 한국어 값이 완전히 같으면 새로 만들지 않고 기존 키를 쓴다. COMMON 키는 한국어 값이 같으면 재사용(뜻이 갈리는 번역은 영어 값을 같이 보고 판단)
- **COMMON 키는 만들거나 고치지 않는다.** 값 생성, 수정 권한은 UX Writer(Dana)에게만 있다. 필요하면 사용자에게 알리고 멈춘다

0. 이름을 짓기 전에 이미 저장된 문구인지 먼저 본다

   ```bash
   python3 scripts/lokalise_key.py similar --ko "<값>" --tag <PageID>
   ```

   - `same_page`: 같은 PageID에 한국어 값이 완전히 같은 키. 규칙상 재사용 대상이라 새로 만들지 않고 그 키를 쓰자고 제안한다
   - `same_common`: COMMON에 한국어 값이 같은 키. 재사용 대상이다. 영어 값(`en`)을 같이 보여주고 뜻이 같은지(예: 좋아요 개수 Likes, 버튼 Like) 사용자와 확인한다
   - `near`: 띄어쓰기, 문장부호만 다른 문구. 막지는 않고 참고로 보여준다. 문구를 기존 표기에 맞출지는 사용자가 정한다
   - COMMON 키 전체(약 400개)를 받아 비교하므로 몇 초 걸린다

1. PageID를 찾는다. 같은 화면의 기존 키를 조회해서 태그를 그대로 쓰고, 처음 쓰는 화면이면 Log Center page id를 확인한다

   ```bash
   python3 scripts/lokalise_key.py find --tag SETTINGS
   python3 scripts/lokalise_key.py find --tag PDP --contains GIFT
   ```

   태그를 모르면 짐작 가는 이름 몇 개로 `find --tag`를 돌려 보고, 그래도 없으면 사용자에게 묻는다
2. 같은 태그의 기존 키에서 모듈 이름을 따른다. 다만 기존 키 중에는 규칙 이전 레거시가 섞여 있으므로(예: `MYPAGE__SHOPPING__LIST__FEEDBACK`의 LIST는 규칙 컴포넌트가 아님) 컴포넌트, 오브젝트는 위 규칙을 우선한다
3. 이름을 지은 근거를 칸마다 한 줄씩 적어 둔다(3단계 확인 때 보여줌)

## 3. 사용자 확인

등록 전에 아래를 채팅에 한 번 보여주고 확인을 받는다. 요청에 이미 키 이름과 값이 확정돼 있으면 다시 묻지 않는다.

- 키 이름, 한국어 값, 태그, 플랫폼, 설명
- 이름을 그렇게 지은 근거(참고한 기존 키 한두 개)
- 이미 저장된 문구 확인 결과(같은 문구, 거의 같은 문구가 없었으면 없었다고 한 줄)

## 4. 등록과 확인

```bash
python3 scripts/lokalise_key.py create --key <KEY> --ko "<값>" --tag <페이지ID> \
  --desc "<화면 위치와 과업>" --dry-run
python3 scripts/lokalise_key.py create ...   # --dry-run 빼고 실행
python3 scripts/lokalise_key.py get --key <KEY>
```

- `create`는 같은 이름의 키가 있으면 만들지 않는다. 같은 PageID나 COMMON에 같은 한국어 값의 키가 있어도 멈춘다. 재사용하지 않고 새로 만들기로 사용자가 정한 뒤에만 `--allow-duplicate-text`를 붙인다
- 미리보기 결과의 `near_text_for_reference`에 거의 같은 문구가 있으면 등록 전에 한 번 알려준다
- 설명은 "어느 화면 > 어느 묶음의 어떤 요소 (과업 이름)" 한 줄
- 한국어 외 언어는 비워 둔다(번역은 다른 담당)
- 등록 뒤 `get`으로 키, 한국어 값, 태그, 플랫폼이 맞는지 확인하고 결과를 그대로 보고한다

## 5. 피그마 표기 (과업 파일에 Lokalise Keys 표기가 있을 때)

- 같은 파일의 기존 `Lokalise Keys` 프레임을 복제해서 대상 화면 프레임 아래 60, 왼쪽 끝 맞춤으로 둔다. 서식을 새로 만들지 않는다
- 텍스트 형식: `KEY / 한국어 값`. 플랫폼별 설명이 필요할 때만 둘째 줄 `ㄴ ...`
- 다른 요소와 겹치지 않는지 확인하고 스크린샷 한 장으로 확인한다
- 피그마 쓰기는 키 등록이 확정된 뒤에만 한다

## 6. 기록

- 과업 폴더가 있으면 등록한 키 이름, 값, 대상 화면을 그 과업의 결정 기록이나 핸드오프에 남긴다(저장 요청 때)

## 7. 방금 만든 키 고치기, 지우기

사용자가 만들었고 아직 개발에 공유하지 않은 키만 이름을 바꾸거나 지운다. 할 때마다 대상 키 정보를 보여주고 확인을 받는다.

```bash
python3 scripts/lokalise_key.py rename --key <지금 이름> --to <새 이름> --confirm <지금 이름> --dry-run
python3 scripts/lokalise_key.py delete --key <KEY> --confirm <KEY> --dry-run
```

- 스크립트가 막는 경우: COMMON 키, `GLB` 태그 키, 한국어 외 번역이 이미 있는 키, 만든 지 3일(`--max-days`)이 넘은 키, `--confirm`이 대상 이름과 다를 때
- 웹 로그인이 공용 계정이라 Lokalise 기록만으로는 누가 만들었는지 가릴 수 없다. 사용자가 만든 키인지, 개발에 키 목록을 보냈는지는 대화와 과업 기록으로 확인하고, 모르면 묻는다
- 개발에 이미 공유한 키는 기준 안이라도 바꾸지 않는다. 새 키를 만들고 기존 키는 그대로 둔 채 사용자에게 알린다
- 이름을 바꾸면 피그마 Lokalise Keys 표기도 같이 바꾼다

## 하지 않는 것

- 토큰을 채팅, 파일, 명령줄 인자에 쓰지 않는다
- 남이 만든 키, COMMON 키, 개발에 공유된 키의 값, 이름 수정과 삭제. 필요하면 사용자에게 알리고 멈춘다
- 사용자 확인 없이 여러 키를 한꺼번에 등록하지 않는다
