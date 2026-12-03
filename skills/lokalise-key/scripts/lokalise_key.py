#!/usr/bin/env python3
"""Lokalise 키 조회, 등록 도구 (공식 API v2, 표준 라이브러리만 사용).

토큰은 아래 순서로 찾는다. 토큰 값은 어디에도 출력하지 않는다.
  1. macOS 키체인: service 이름 "lokalise-api-token"
     저장: security add-generic-password -a "$USER" -s lokalise-api-token -w
  2. 환경변수 LOKALISE_API_TOKEN

사용 예:
  lokalise_key.py check
  lokalise_key.py languages
  lokalise_key.py find --tag SETTINGS
  lokalise_key.py find --tag PDP --contains GIFT
  lokalise_key.py get --key PDP__GIFT__BUTTON
  lokalise_key.py create --key SETTINGS__MYINFO__LIST__DELIVERYADDRESS --ko "배송지 관리" \
      --tag SETTINGS --desc "앱 설정 > 내 정보 관리 목록의 배송지 관리 메뉴" --dry-run
"""
import argparse
import json
import os
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.lokalise.com/api2"
DEFAULT_PROJECT = "4503587264f1c19aeb3091.86497773"  # Unified Ohouse
KEYCHAIN_SERVICE = "lokalise-api-token"
VALID_PLATFORMS = {"ios", "android", "web", "other"}


def token():
    try:
        out = subprocess.run(
            ["security", "find-generic-password", "-s", KEYCHAIN_SERVICE, "-w"],
            capture_output=True, text=True, timeout=10,
        )
        if out.returncode == 0 and out.stdout.strip():
            return out.stdout.strip()
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass
    t = os.environ.get("LOKALISE_API_TOKEN", "").strip()
    if t:
        return t
    sys.exit(
        "토큰 없음: 키체인(service lokalise-api-token)이나 환경변수 LOKALISE_API_TOKEN 에 Lokalise API 토큰을 저장해야 함.\n"
        "저장 명령(본인이 직접 실행): security add-generic-password -a \"$USER\" -s lokalise-api-token -w"
    )


def call(method, path, params=None, body=None):
    url = API + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("X-Api-Token", token())
    req.add_header("Accept", "application/json")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode() or "{}"), dict(r.headers)
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")[:500]
        sys.exit(f"API 오류 {e.code}: {detail}")
    except urllib.error.URLError as e:
        sys.exit(f"연결 실패: {e.reason}")


def key_name(k):
    n = k.get("key_name")
    if isinstance(n, dict):
        vals = [v for v in n.values() if v]
        return vals[0] if vals else ""
    return n or ""


def ko_value(k):
    for t in k.get("translations", []) or []:
        if str(t.get("language_iso", "")).lower().startswith("ko"):
            return t.get("translation", "")
    return ""


def en_value(k):
    for t in k.get("translations", []) or []:
        if str(t.get("language_iso", "")).lower() in ("en", "en_us", "en-us"):
            return t.get("translation", "")
    return ""


def norm(text):
    """띄어쓰기, 문장부호를 빼고 비교용으로 만든다."""
    return "".join(ch for ch in (text or "").lower() if ch.isalnum() or ch in "%[]")


COMMON_TAG = "COMMON"


def same_text_check(project, ko, tags):
    """같은 페이지 태그와 COMMON 태그에서 같은 문구, 거의 같은 문구를 찾는다."""
    pools = {}
    for t in (tags or []):
        pools[t] = list_keys(project, {"filter_tags": t})
    if COMMON_TAG not in pools:
        pools[COMMON_TAG] = list_keys(project, {"filter_tags": COMMON_TAG})
    exact_page, exact_common, near = [], [], []
    seen = set()
    target, target_n = ko.strip(), norm(ko)
    for tag, keys in pools.items():
        for k in keys:
            kid = k.get("key_id")
            if kid in seen:
                continue
            v = ko_value(k)
            if not v:
                continue
            is_common = tag == COMMON_TAG or key_name(k).upper().startswith("COMMON__")
            item = {**summarize(k), "en": en_value(k)}
            if v.strip() == target:
                (exact_common if is_common else exact_page).append(item)
                seen.add(kid)
            elif target_n and norm(v) == target_n:
                near.append(item)
                seen.add(kid)
    return {"same_page": exact_page, "same_common": exact_common, "near": near}


def summarize(k):
    return {
        "key_id": k.get("key_id"),
        "key": key_name(k),
        "ko": ko_value(k),
        "tags": k.get("tags", []),
        "platforms": k.get("platforms", []),
        "description": k.get("description", ""),
    }


def list_keys(project, params):
    page, out = 1, []
    base = {"include_translations": 1, "limit": 500}
    base.update(params)
    while True:
        res, headers = call("GET", f"/projects/{project}/keys", {**base, "page": page})
        out.extend(res.get("keys", []))
        pages = int(headers.get("X-Pagination-Page-Count") or headers.get("x-pagination-page-count") or 1)
        if page >= pages:
            return out
        page += 1


def ko_iso(project):
    res, _ = call("GET", f"/projects/{project}/languages", {"limit": 100})
    for lang in res.get("languages", []):
        if str(lang.get("lang_iso", "")).lower().startswith("ko"):
            return lang["lang_iso"]
    sys.exit("프로젝트에 한국어 언어가 없음")


def guard_editable(k, max_days, confirm):
    """이름 바꾸기, 삭제 전 안전 확인. 막히면 이유를 출력하고 종료."""
    import time
    name = key_name(k)
    reasons = []
    if confirm != name:
        reasons.append("--confirm 에 대상 키 이름을 그대로 넣어야 함")
    if name.upper().startswith("COMMON__"):
        reasons.append("COMMON 키는 UX Writer만 수정 가능")
    if "GLB" in (k.get("tags") or []):
        reasons.append("GLB 태그 키(글로벌 번역 요청됨)")
    other = [t.get("language_iso") for t in k.get("translations", []) or []
             if t.get("translation") and not str(t.get("language_iso", "")).lower().startswith("ko")]
    if other:
        reasons.append(f"한국어 외 번역이 이미 있음: {other}")
    age_days = (time.time() - int(k.get("created_at_timestamp") or 0)) / 86400
    if age_days > max_days:
        reasons.append(f"만든 지 {age_days:.1f}일, 기준 {max_days}일 초과(개발에 공유됐을 수 있음)")
    if reasons:
        print(json.dumps({"done": False, "key": summarize(k), "blocked": reasons}, ensure_ascii=False, indent=1))
        sys.exit(1)


def one_key(project, name):
    found = [k for k in list_keys(project, {"filter_keys": name}) if key_name(k) == name]
    if not found:
        sys.exit(f"키 없음: {name}")
    return found[0]


def cmd_rename(a):
    k = one_key(a.project, a.key)
    guard_editable(k, a.max_days, a.confirm)
    if [x for x in list_keys(a.project, {"filter_keys": a.to}) if key_name(x) == a.to]:
        sys.exit(f"새 이름이 이미 있음: {a.to}")
    body = {"key_name": a.to}
    if a.desc is not None:
        body["description"] = a.desc
    if a.dry_run:
        print(json.dumps({"dry_run": True, "from": a.key, "to": a.to, "body": body}, ensure_ascii=False, indent=1))
        return
    res, _ = call("PUT", f"/projects/{a.project}/keys/{k['key_id']}", body=body)
    print(json.dumps({"done": True, "renamed": summarize(res.get("key", {}))}, ensure_ascii=False, indent=1))


def cmd_delete(a):
    k = one_key(a.project, a.key)
    guard_editable(k, a.max_days, a.confirm)
    if a.dry_run:
        print(json.dumps({"dry_run": True, "would_delete": summarize(k)}, ensure_ascii=False, indent=1))
        return
    call("DELETE", f"/projects/{a.project}/keys/{k['key_id']}")
    print(json.dumps({"done": True, "deleted": summarize(k)}, ensure_ascii=False, indent=1))


def cmd_check(a):
    res, _ = call("GET", f"/projects/{a.project}")
    print(json.dumps({"ok": True, "project": res.get("name"), "project_id": a.project}, ensure_ascii=False))


def cmd_languages(a):
    res, _ = call("GET", f"/projects/{a.project}/languages", {"limit": 100})
    print(json.dumps([{"iso": l.get("lang_iso"), "name": l.get("lang_name")} for l in res.get("languages", [])], ensure_ascii=False, indent=1))


def cmd_find(a):
    params = {}
    if a.tag:
        params["filter_tags"] = a.tag
    if a.keys:
        params["filter_keys"] = a.keys
    if not params:
        sys.exit("--tag 나 --keys 중 하나는 필요")
    keys = [summarize(k) for k in list_keys(a.project, params)]
    if a.contains:
        c = a.contains.lower()
        keys = [k for k in keys if c in k["key"].lower() or c in (k["ko"] or "").lower()]
    print(json.dumps({"count": len(keys), "keys": keys[: a.limit]}, ensure_ascii=False, indent=1))


def cmd_similar(a):
    print(json.dumps(same_text_check(a.project, a.ko, a.tag), ensure_ascii=False, indent=1))


def cmd_get(a):
    keys = list_keys(a.project, {"filter_keys": a.key})
    exact = [summarize(k) for k in keys if key_name(k) == a.key]
    print(json.dumps({"found": bool(exact), "keys": exact}, ensure_ascii=False, indent=1))


def cmd_create(a):
    platforms = [p.strip().lower() for p in a.platform.split(",") if p.strip()]
    bad = [p for p in platforms if p not in VALID_PLATFORMS]
    if bad or not platforms:
        sys.exit(f"플랫폼 값 확인: {bad or '비어 있음'} (ios, android, web, other)")
    existing = [k for k in list_keys(a.project, {"filter_keys": a.key}) if key_name(k) == a.key]
    if existing:
        print(json.dumps({"created": False, "reason": "이미 있는 키", "keys": [summarize(k) for k in existing]}, ensure_ascii=False, indent=1))
        return
    found = same_text_check(a.project, a.ko, a.tag)
    if (found["same_page"] or found["same_common"]) and not a.allow_duplicate_text:
        print(json.dumps({"created": False,
                          "reason": "재사용 후보가 있음(같은 페이지 태그나 COMMON에 같은 한국어 값). 재사용 검토 후 새로 만들 때만 --allow-duplicate-text 로 재실행",
                          **found}, ensure_ascii=False, indent=1))
        return
    entry = {
        "key_name": a.key,
        "platforms": platforms,
        "tags": a.tag or [],
        "translations": [{"language_iso": ko_iso(a.project), "translation": a.ko}],
    }
    if a.desc:
        entry["description"] = a.desc
    if a.dry_run:
        print(json.dumps({"dry_run": True, "would_create": entry, "near_text_for_reference": found["near"]}, ensure_ascii=False, indent=1))
        return
    res, _ = call("POST", f"/projects/{a.project}/keys", body={"keys": [entry]})
    if res.get("errors"):
        sys.exit("등록 실패: " + json.dumps(res["errors"], ensure_ascii=False))
    print(json.dumps({"created": True, "keys": [summarize(k) for k in res.get("keys", [])]}, ensure_ascii=False, indent=1))


def main():
    p = argparse.ArgumentParser(description="Lokalise 키 조회, 등록")
    p.add_argument("--project", default=os.environ.get("LOKALISE_PROJECT_ID", DEFAULT_PROJECT))
    s = p.add_subparsers(dest="cmd", required=True)
    s.add_parser("check").set_defaults(f=cmd_check)
    s.add_parser("languages").set_defaults(f=cmd_languages)
    f = s.add_parser("find")
    f.add_argument("--tag", help="페이지 ID 태그, 예: SETTINGS")
    f.add_argument("--keys", help="정확한 키 이름, 쉼표로 여러 개")
    f.add_argument("--contains", help="키 이름이나 한국어 값에 들어간 글자로 거르기")
    f.add_argument("--limit", type=int, default=80)
    f.set_defaults(f=cmd_find)
    m = s.add_parser("similar", help="같은 페이지 태그와 COMMON에서 같은 문구, 거의 같은 문구 찾기")
    m.add_argument("--ko", required=True)
    m.add_argument("--tag", action="append")
    m.set_defaults(f=cmd_similar)
    g = s.add_parser("get")
    g.add_argument("--key", required=True)
    g.set_defaults(f=cmd_get)
    c = s.add_parser("create")
    c.add_argument("--key", required=True)
    c.add_argument("--ko", required=True, help="한국어 값")
    c.add_argument("--tag", action="append", help="페이지 ID 태그, 여러 번 가능")
    c.add_argument("--platform", default="ios,android,web,other")
    c.add_argument("--desc", default="")
    c.add_argument("--dry-run", action="store_true")
    c.add_argument("--allow-duplicate-text", action="store_true")
    c.set_defaults(f=cmd_create)
    r = s.add_parser("rename", help="방금 만든 키의 이름 바꾸기 (안전 확인 포함)")
    r.add_argument("--key", required=True)
    r.add_argument("--to", required=True)
    r.add_argument("--desc", default=None, help="설명도 바꿀 때")
    r.add_argument("--confirm", required=True, help="대상 키 이름을 한 번 더")
    r.add_argument("--max-days", type=float, default=3)
    r.add_argument("--dry-run", action="store_true")
    r.set_defaults(f=cmd_rename)
    d = s.add_parser("delete", help="방금 만든 키 삭제 (안전 확인 포함)")
    d.add_argument("--key", required=True)
    d.add_argument("--confirm", required=True, help="대상 키 이름을 한 번 더")
    d.add_argument("--max-days", type=float, default=3)
    d.add_argument("--dry-run", action="store_true")
    d.set_defaults(f=cmd_delete)
    a = p.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
