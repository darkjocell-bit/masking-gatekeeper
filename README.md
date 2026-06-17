# 🔒 Masking Gatekeeper · 데이터 마스킹 게이트키퍼

**Use an LLM on sensitive spreadsheets — without the real data ever leaving your PC.**

<p align="center">
  <img src="demo.svg" alt="real data → mask → AI → un-mask, all without the real values leaving your PC" width="100%">
</p>

Mask the names and numbers in a CSV, send **only the masked version** to an AI (Claude, ChatGPT…),
then **un‑mask the answer locally on your own machine**. The real values and the restore keys
never cross the boundary to the AI.

> ⚠️ Masking is **not** perfect anonymization. See [Limitations](#limitations--한계).

![Python](https://img.shields.io/badge/python-3.10%2B-blue) ![License: MIT](https://img.shields.io/badge/license-MIT-green) ![No data leaves PC](https://img.shields.io/badge/real%20data-stays%20local-success)

---

## What it does

```
[ Your PC ]                                  [ Outside = AI ]
가람상사, 12,500,000  ──── mask ────▶  ABCD_003, 4831.2
                                        (the AI only ever sees the fake values)
                                                │
real report  ◀──── un‑mask (local) ──── "ABCD_003 is #1 in sales"
"가람상사 is #1"   (only on this PC)
```

- **Text** (names / accounts) → fake codes like `ABCD_003` (the same value always maps to the same code).
- **Numbers** (amounts) → transformed per‑column with a different scale/offset (order is preserved, the real figure is not).
- The **code↔original map (restore key)** is written to a separate `_키_공유금지` (“do‑not‑share key”) folder and **never leaves your PC**.

**Why un‑mask locally and not via the AI?** If you asked the AI to un‑mask, the real names would re‑enter the AI’s context — defeating the point. So un‑masking always happens on your PC; the AI only ever sees fakes.

Pure Python **standard library** engine (no pandas) — end users need no extra install for the core. The desktop app uses [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter).

---

## 한국어 안내

민감한 표 데이터(거래처·이름·금액 등)를 **진짜 값은 가린 채로** 외부 AI에게 분석을 맡기고,
AI 답변은 **내 PC에서 다시 진짜 이름으로 되돌리는** 도구입니다.

> 핵심: 진짜 데이터는 이 PC 밖으로 나가지 않습니다. AI에는 **가짜 코드와 변형된 숫자만** 전달됩니다.

📊 제품 소개 그림: **`소개_인포그래픽.html`** (브라우저로 열어 보세요. 데이터가 나갈 땐 모자이크, 돌아오면 원래대로 되는 흐름을 애니메이션으로 보여줍니다.)

### 빠른 사용법

소스로 실행: 윈도우 파이썬 3.10+ 에서 `pip install customtkinter` 후 `python app.py` (또는 `실행.bat`).
EXE로 쓰려면 `build_exe.bat` 으로 빌드 — 자세한 건 [배포(EXE) 만들기](#배포exe-만들기).

처음 켜면 프로그램 옆에 폴더 4개가 생깁니다:
`1_원본` · `2_마스킹` · `3_언마스킹` · `_키_공유금지`(복원 키 — **절대 공유 금지**).

1. **① 원본** — 분석할 CSV를 `1_원본` 폴더에 넣고(엑셀이면 CSV로 저장) 목록에서 선택.
   - 가릴 컬럼/숫자 컬럼이 자동으로 채워집니다(체크박스). 분석 기준(지역·기간)은 두 칸 모두 해제하면 그대로 유지됩니다.
   - 질문 입력 (예: "지역별 1위 거래처 알려줘").
2. **② 마스킹 실행** → `2_마스킹` 폴더에 마스킹 CSV 저장 + 프롬프트 자동 복사 → **AI 채팅에 붙여넣기(Ctrl+V)**.
3. **③ 언마스킹** — AI 답변을 칸에 붙여넣고 실행 → `3_언마스킹` 폴더에 진짜 이름 보고서 저장.

폴더는 [폴더 변경]으로 바꿀 수 있고 `config.json`에 기억됩니다.
코드↔원본 대응표(복원 키)는 `_키_공유금지` 폴더에 저장됩니다 — **이 폴더는 절대 공유 금지**(있으면 누구나 복원 가능). 마스킹 결과(`2_마스킹`)와 분리 보관해 실수 공유를 막습니다.

---

## Limitations · 한계

알고 쓰세요. 마스킹은 **완벽한 익명화·보안 인증이 아닙니다.**

- **안 가린 분석 기준**(노선·지역·기간 등)은 그대로 전달됩니다. 패턴이 아주 특이하면 추론될 수 있습니다.
- 숫자는 **순위/대소는 보존**하되 변형됩니다 — **합계·평균 같은 절대 수치는 부정확**합니다. "1위 거래처", "하위 10%" 같은 **순위 분석용**입니다.
- CSV 기준입니다. 엑셀은 CSV로 저장해서 쓰세요(한글 cp949·UTF‑8 모두 읽음).
- 외부 AI에 마스킹 데이터를 보내는 것·무엇을 가릴지 판단하는 것은 **사용자 책임**입니다. 소속 조직의 보안 규정과 AI 서비스 약관을 직접 확인하세요.

본 소프트웨어는 "있는 그대로(AS‑IS)" 제공되며 마스킹의 완전성을 보증하지 않습니다(자세한 건 [LICENSE](LICENSE)).

---

## For developers

```bash
python -m unittest test_engine -v   # unit tests (stdlib only)
python demo.py                       # full pipeline demo — proves 0 leak end‑to‑end
```

Files: `engine.py` (masking engine) · `app.py` (desktop UI) · `demo.py` · `test_engine.py` · `sample.csv`.

### 배포(EXE) 만들기

`build_exe.bat` 더블클릭 → `dist\마스킹게이트키퍼\` 폴더 생성(콘솔 창 없음). **그 폴더를 통째로 zip** 해서 배포.
- onedir(폴더형)이라 단일 exe보다 **백신 오탐이 적습니다**. `_internal` 폴더는 exe 옆에 그대로 둬야 실행됩니다.
- 받는 사람: 압축 풀고 안의 `마스킹게이트키퍼.exe` 실행(쓰기 가능한 위치에서). 윈도우 전용.

---

## License

[MIT](LICENSE) — free to use, modify, and share.
