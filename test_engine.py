"""엔진 단위 테스트 — 설치 없이 표준 라이브러리만.

실행:  python -m unittest test_engine -v   (또는  python test_engine.py)
"""

import os
import tempfile
import unittest

import engine


def small_table():
    fieldnames = ["거래처", "지역", "매출"]
    rows = [
        {"거래처": "가나상사", "지역": "서울", "매출": "1000"},
        {"거래처": "다라물산", "지역": "부산", "매출": "2000"},
        {"거래처": "가나상사", "지역": "서울", "매출": "1500"},
    ]
    return fieldnames, rows


class MaskTest(unittest.TestCase):
    def test_names_masked_and_consistent(self):
        fn, rows = small_table()
        masked, mapping = engine.mask_rows(fn, rows, ["거래처"], ["매출"])
        # 원본 이름이 사라짐
        for r in masked:
            self.assertNotIn(r["거래처"], ("가나상사", "다라물산"))
        # 같은 원본 -> 같은 코드 (1행과 3행 모두 가나상사)
        self.assertEqual(masked[0]["거래처"], masked[2]["거래처"])
        self.assertNotEqual(masked[0]["거래처"], masked[1]["거래처"])

    def test_kept_column_unchanged(self):
        fn, rows = small_table()
        masked, _ = engine.mask_rows(fn, rows, ["거래처"], ["매출"])
        # 지역은 가릴 대상이 아니므로 그대로
        self.assertEqual([r["지역"] for r in masked], ["서울", "부산", "서울"])

    def test_numbers_transformed(self):
        fn, rows = small_table()
        masked, mapping = engine.mask_rows(fn, rows, ["거래처"], ["매출"])
        self.assertIn("매출", mapping["numbers"])
        # 변형됐으니 원본 문자열과 달라야 함
        self.assertNotEqual(masked[0]["매출"], "1000")

    def test_unmask_restores(self):
        fn, rows = small_table()
        masked, mapping = engine.mask_rows(fn, rows, ["거래처"], ["매출"])
        code = mapping["names"]["거래처"]["가나상사"]
        answer = f"1위는 {code} 입니다."
        self.assertEqual(engine.unmask_text(answer, mapping), "1위는 가나상사 입니다.")

    def test_unmask_word_boundary(self):
        # M0_001 이 M0_0011 에 잘못 섞이면 안 됨
        mapping = {"names": {"c": {"진짜A": "M0_001", "진짜B": "M0_0011"}}, "numbers": {}}
        self.assertEqual(engine.unmask_text("M0_0011 와 M0_001", mapping), "진짜B 와 진짜A")

    def test_collision_raises(self):
        # 원본이 '그 컬럼에 생성될 코드 형식'(X_###)과 같으면 역치환이 모호 -> 거부.
        # 컬럼명 "X" -> prefix "X", 고유값 2개 -> width 3.
        fn = ["X"]
        rows = [{"X": "X_001"}, {"X": "X_002"}]
        with self.assertRaises(ValueError):
            engine.mask_rows(fn, rows, ["X"], [])

    def test_roundtrip_no_leak(self):
        fn, rows = small_table()
        masked, mapping = engine.mask_rows(fn, rows, ["거래처"], ["매출"])
        masked_csv = engine.rows_to_csv(fn, masked)
        self.assertNotIn("가나상사", masked_csv)
        self.assertNotIn("다라물산", masked_csv)


class ReadCsvTest(unittest.TestCase):
    def test_reads_cp949(self):
        # 한국 엑셀이 흔히 내보내는 cp949 인코딩도 읽혀야 한다.
        fd, path = tempfile.mkstemp(suffix=".csv")
        os.close(fd)
        with open(path, "w", encoding="cp949", newline="") as f:
            f.write("거래처,매출\n가나상사,1000\n")
        try:
            fieldnames, rows = engine.read_csv(path)
            self.assertEqual(fieldnames, ["거래처", "매출"])
            self.assertEqual(rows[0]["거래처"], "가나상사")
        finally:
            os.remove(path)


if __name__ == "__main__":
    unittest.main(verbosity=2)
