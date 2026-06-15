"""전체 파이프라인 데모 — 설치 없이 바로 실행해서 '진짜 데이터가 안 새는지' 눈으로 확인.

실행:  python demo.py
"""

from pathlib import Path

import engine

HERE = Path(__file__).parent


def main():
    fieldnames, rows = engine.read_csv(HERE / "sample.csv")
    print(f"[1] 원본 {len(rows)}행 / 컬럼: {fieldnames}\n")

    # 거래처/담당자는 가리고, 지역은 분석 기준이라 그대로 둔다. 숫자 2개는 변형.
    name_cols = ["거래처", "담당자"]
    number_cols = ["월매출", "마진율"]

    masked, mapping = engine.mask_rows(fieldnames, rows, name_cols, number_cols)
    masked_csv = engine.rows_to_csv(fieldnames, masked)
    print("[2] AI에 보낼 마스킹 데이터 (진짜 이름·금액 없음):")
    print(masked_csv)

    # 진짜 이름이 마스킹 결과에 단 하나도 없어야 한다.
    leaked = [
        v
        for col in name_cols
        for v in {r[col] for r in rows}
        if v and v in masked_csv
    ]
    assert not leaked, f"유출! 마스킹 결과에 원본이 남음: {leaked}"
    print("[검증 A] 원본 이름이 마스킹 데이터에 0건 노출 [OK]\n")

    prompt = engine.build_prompt("지역별 월매출 합계와 1위 거래처를 알려줘", masked_csv)
    print("[3] (참고) AI에 붙여넣을 프롬프트 앞부분:")
    print("\n".join(prompt.splitlines()[:6]) + "\n...\n")

    # AI가 코드로 답했다고 가정 (실제 AI 대신 시뮬레이션).
    a_code = mapping["names"]["거래처"]["가람상사"]
    b_code = mapping["names"]["담당자"]["박지호"]
    fake_ai_answer = (
        f"서울 지역 1위 거래처는 {a_code} 이고, 담당자 {b_code} 의 거래처 매출이 큽니다. "
        f"({a_code} 의 추세가 안정적)"
    )
    print(f"[4] AI 답변(마스킹 코드 그대로):\n{fake_ai_answer}\n")

    restored = engine.unmask_text(fake_ai_answer, mapping)
    print(f"[5] 내 PC에서 되돌린 진짜 보고서:\n{restored}\n")

    assert "가람상사" in restored and "박지호" in restored, "되돌리기 실패"
    assert a_code not in restored and b_code not in restored, "코드가 안 지워짐"
    print("[검증 B] 코드 -> 원래 이름 정확히 복원 [OK]")
    print("\n=== PASS: 마스킹 -> 분석 -> 언마스킹 전체 통과 ===")


if __name__ == "__main__":
    main()
