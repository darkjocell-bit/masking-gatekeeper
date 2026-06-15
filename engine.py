"""범용 데이터 마스킹 게이트키퍼 — 엔진.

표준 라이브러리만 사용(설치 불필요). 어떤 CSV 표든 받아서
- 이름/거래처 같은 텍스트 컬럼 -> 가짜 코드(M0_001 ...)로 치환
- 숫자/금액 컬럼 -> 컬럼마다 다른 비율로 변형(진짜 숫자 못 알아보게)
- 나머지(지역/기간 등 분석 기준) -> 그대로 유지
한 뒤, AI 답변에 섞인 코드를 다시 원래 값으로 되돌린다.

매핑(원본<->코드 대응표)은 메모리에서만 보관할 것. 디스크/로그에 저장 금지.
"""

import csv
import io
import json
import random
import re

# 코드/배율 생성은 CSPRNG로 (예측 불가).
_rng = random.SystemRandom()


def read_csv(path):
    """CSV 파일 -> (fieldnames, rows[list[dict]])."""
    # 한국 엑셀 CSV는 cp949가 흔해서, utf-8 디코딩 실패 시 폴백한다.
    for enc in ("utf-8-sig", "cp949"):
        try:
            with open(path, newline="", encoding=enc) as f:
                reader = csv.DictReader(f)
                rows = list(reader)
                return list(reader.fieldnames or []), rows
        except UnicodeDecodeError:
            continue
    raise ValueError("파일 인코딩을 읽을 수 없습니다 (UTF-8/CP949 아님). 엑셀에서 'CSV UTF-8'로 저장해 보세요.")


def suggest_roles(fieldnames, rows):
    """각 컬럼을 자동 분류: 값이 전부 숫자면 number, 아니면 name(가릴 대상).

    사용자가 GUI에서 분석 기준 컬럼(지역/기간 등)은 직접 빼면 그대로 유지된다.
    """
    name_cols, number_cols = [], []
    for col in fieldnames:
        vals = [r.get(col, "") for r in rows if r.get(col) not in (None, "")]
        if vals and all(_is_number(v) for v in vals):
            number_cols.append(col)
        else:
            name_cols.append(col)
    return name_cols, number_cols


def mask_rows(fieldnames, rows, name_cols, number_cols):
    """(masked_rows, mapping) 반환. name_cols/number_cols 밖의 컬럼은 그대로 둠."""
    masked = [dict(r) for r in rows]
    mapping = {"names": {}, "numbers": {}}
    used_prefixes = {}

    for idx, col in enumerate(name_cols):
        if col not in fieldnames:
            continue
        prefix = _unique_prefix(col, idx, used_prefixes)
        originals = _ordered_unique([r.get(col, "") for r in masked])
        width = max(3, len(str(len(originals))))
        _check_no_collision(col, originals, prefix, width)
        token_map = _anon_map(originals, prefix, width)
        mapping["names"][col] = token_map
        for r in masked:
            v = r.get(col, "")
            if v not in (None, ""):
                r[col] = token_map[v]

    for col in number_cols:
        if col not in fieldnames:
            continue
        scale = round(_rng.uniform(0.1, 10.0), 4)
        offset = round(_rng.uniform(-50.0, 50.0), 4)
        mapping["numbers"][col] = [scale, offset]
        for r in masked:
            v = r.get(col, "")
            if _is_number(v):
                r[col] = str(round(float(str(v).replace(",", "")) * scale + offset, 2))

    return masked, mapping


def unmask_text(text, mapping):
    """AI 답변 속 코드(M0_001 ...)를 원래 값으로 1패스 치환.

    - 단어경계로 부분일치 충돌 차단(M0_001 이 M0_0011 과 안 섞임)
    - 길이 내림차순 1회 통과로 코드끼리 재귀 치환 차단
    - 숫자 변형은 일부러 안 되돌림(AI는 코드/값 그대로 답하도록 프롬프트로 통제)
    """
    pairs = []
    for token_map in mapping.get("names", {}).values():
        for original, masked in token_map.items():
            pairs.append((str(masked), str(original)))
    if not pairs:
        return text

    pairs.sort(key=lambda p: len(p[0]), reverse=True)
    lookup = {masked: original for masked, original in pairs}
    # ASCII 한정 lookahead — 한글 등은 코드 경계로 인정.
    pattern = re.compile(
        "|".join(re.escape(masked) + r"(?![A-Za-z0-9_])" for masked, _ in pairs)
    )
    return pattern.sub(lambda m: lookup[m.group(0)], text)


def rows_to_csv(fieldnames, rows):
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()


def save_mapping(mapping, path):
    """매핑(원본<->코드)을 로컬 파일로 저장. 이 파일이 있으면 복원 가능 -> 외부 공유 금지."""
    with open(path, "w", encoding="utf-8") as f:
        json.dump(mapping, f, ensure_ascii=False)


def load_mapping(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def build_prompt(question, masked_csv):
    """AI에 그대로 붙여넣을 프롬프트. 진짜 데이터 없음(마스킹된 값만)."""
    return f"""다음은 민감정보가 가려진(마스킹된) 표 데이터입니다.
- 이름/거래처 같은 텍스트는 가짜 코드로, 숫자/금액은 변형된 값으로 바뀌어 있습니다.
- 실제 이름이나 실제 금액을 추측하지 말고, 표에 나온 코드와 값 그대로만 사용해 답하세요.
- 결론에 등장하는 대상은 반드시 표의 코드 그대로 표기하세요(그래야 제 PC에서 원래 이름으로 자동 복원됩니다).

[질문]
{question}

[데이터(CSV)]
{masked_csv}"""


# ---- 내부 헬퍼 ----

def _is_number(v):
    try:
        float(str(v).replace(",", ""))
        return True
    except (ValueError, TypeError):
        return False


def _ordered_unique(values):
    seen, out = set(), []
    for v in values:
        if v in (None, ""):
            continue
        if v not in seen:
            seen.add(v)
            out.append(v)
    return out


def _unique_prefix(col, idx, used):
    base = re.sub(r"[^A-Za-z0-9]", "", str(col)).upper()[:4] or f"M{idx}"
    prefix = base
    n = 2
    while prefix in used:
        prefix = f"{base}{n}"
        n += 1
    used[prefix] = col
    return prefix


def _anon_map(values, prefix, width):
    capacity = 10 ** width
    if len(values) > capacity:
        raise ValueError(
            f"'{prefix}' 고유값 {len(values)}개가 코드 폭({width}자리, 최대 {capacity}개)을 초과"
        )
    indices = list(range(len(values)))
    _rng.shuffle(indices)
    return {v: f"{prefix}_{i:0{width}d}" for v, i in zip(values, indices)}


def _check_no_collision(col, values, prefix, width):
    pat = re.compile(rf"^{re.escape(prefix)}_\d{{{width}}}$")
    for v in values:
        if isinstance(v, str) and pat.match(v):
            raise ValueError(
                f"'{col}' 원본 '{v}'이 코드 형식과 충돌 — 컬럼을 정제하거나 가릴 대상에서 제외"
            )
