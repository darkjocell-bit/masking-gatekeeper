"""데이터 마스킹 게이트키퍼 — 화면 프로그램 (다크 네이비 카드 UI).

  ① 원본 폴더에서 CSV 선택 → 컬럼 체크(가릴/숫자)
  ② 마스킹  -> 2_마스킹 폴더에 저장 + 프롬프트 자동 복사 (AI에 붙여넣기)
  ③ AI 답변 붙여넣고 언마스킹 -> 3_언마스킹 폴더에 저장
진짜 데이터는 이 PC 밖으로 안 나간다. 복원 키는 _키_공유금지 폴더에 분리 보관.
"""

import json
import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk

import engine

FONT = "맑은 고딕"
# 짙은 네이비 + 신뢰감 팔레트
WIN   = "#0e1626"   # 창 배경
CARD  = "#172338"   # 카드
SUB   = "#1f2f4a"   # 입력/리스트 표면
ACC   = "#3b82f6"   # 강조(파랑) — 마스킹
ACC_H = "#2f6fe0"
OK    = "#22a06b"   # 언마스킹(초록)
OK_H  = "#1c8a5b"
TXT   = "#e8edf5"
MUT   = "#8a97ad"
BRD   = "#2a3a59"
GOOD  = "#7fd8a8"


def app_dir():
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).parent


CONFIG_PATH = app_dir() / "config.json"
DEFAULT_DIRS = {
    "raw": str(app_dir() / "1_원본"),
    "masked": str(app_dir() / "2_마스킹"),
    "unmasked": str(app_dir() / "3_언마스킹"),
}
KEYS_DIR = app_dir() / "_키_공유금지"


def load_dirs():
    if CONFIG_PATH.exists():
        try:
            saved = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            return {k: saved.get(k, v) for k, v in DEFAULT_DIRS.items()}
        except (json.JSONDecodeError, OSError):
            pass
    return dict(DEFAULT_DIRS)


def save_dirs(dirs):
    try:
        CONFIG_PATH.write_text(json.dumps(dirs, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError:
        pass


def _short(path):
    parts = Path(path).parts
    return "…\\" + "\\".join(parts[-2:]) if len(parts) > 2 else path


class App:
    def __init__(self, root):
        self.root = root
        self.dirs = load_dirs()
        for d in list(self.dirs.values()) + [str(KEYS_DIR)]:
            Path(d).mkdir(parents=True, exist_ok=True)

        self.fieldnames, self.rows = [], []
        self.stem, self.mapping = None, None
        self.mask_vars, self.num_vars, self.file_buttons = {}, {}, {}

        root.title("데이터 마스킹 게이트키퍼")
        root.geometry("860x1000")
        root.configure(fg_color=WIN)

        outer = ctk.CTkScrollableFrame(root, fg_color=WIN)
        outer.pack(fill="both", expand=True)

        self._header(outer)
        self._raw_card(outer)
        self._mask_card(outer)
        self._unmask_card(outer)

        self.status = ctk.CTkLabel(root, text="원본 폴더에서 CSV를 고르세요.",
                                   text_color=MUT, anchor="w", font=(FONT, 11))
        self.status.pack(fill="x", padx=22, pady=(0, 8))

        self.refresh_raw_list()

    # ---- 화면 ----

    def _header(self, p):
        h = ctk.CTkFrame(p, fg_color="transparent")
        h.pack(fill="x", padx=18, pady=(12, 2))
        ctk.CTkLabel(h, text="🛡  데이터 마스킹 게이트키퍼",
                     font=(FONT, 22, "bold"), text_color=TXT).pack(anchor="w")
        ctk.CTkLabel(h, text="진짜 데이터는 내 PC 밖으로 나가지 않습니다 · 원본 → 마스킹 → 언마스킹",
                     font=(FONT, 12), text_color=MUT).pack(anchor="w", pady=(2, 0))

    def _card(self, p, icon, title):
        f = ctk.CTkFrame(p, fg_color=CARD, corner_radius=16, border_width=1, border_color=BRD)
        f.pack(fill="x", padx=18, pady=9)
        head = ctk.CTkFrame(f, fg_color="transparent")
        head.pack(fill="x", padx=16, pady=(14, 2))
        ctk.CTkLabel(head, text=f"{icon}  {title}", font=(FONT, 15, "bold"),
                     text_color=TXT).pack(side="left")
        return f, head

    def _dir_btn(self, parent, key):
        ctk.CTkButton(parent, text="폴더 변경", width=74, height=26, font=(FONT, 11),
                      fg_color=SUB, hover_color=BRD, text_color=TXT,
                      command=lambda: self.change_dir(key)).pack(side="right")

    def _raw_card(self, p):
        card, head = self._card(p, "📂", "① 원본")
        self.raw_label = ctk.CTkLabel(head, text=_short(self.dirs["raw"]), font=(FONT, 11), text_color=MUT)
        self.raw_label.pack(side="left", padx=10)
        self._dir_btn(head, "raw")
        ctk.CTkButton(head, text="새로고침", width=70, height=26, font=(FONT, 11),
                      fg_color=SUB, hover_color=BRD, text_color=TXT,
                      command=self.refresh_raw_list).pack(side="right", padx=4)

        self.file_box = ctk.CTkFrame(card, fg_color=SUB, corner_radius=10)
        self.file_box.pack(fill="x", padx=16, pady=8)

        ctk.CTkLabel(card, text="컬럼 선택 — 가릴(이름 가리기) · 숫자(변형) · 둘 다 끄면 그대로 노출",
                     font=(FONT, 11), text_color=MUT).pack(anchor="w", padx=18)
        self.cols_frame = ctk.CTkFrame(card, fg_color="transparent")
        self.cols_frame.pack(fill="x", padx=14, pady=(2, 6))

        ctk.CTkLabel(card, text="질문", font=(FONT, 12, "bold"), text_color=TXT).pack(anchor="w", padx=18, pady=(4, 0))
        self.question = ctk.CTkTextbox(card, height=54, fg_color=SUB, text_color=TXT, corner_radius=10)
        self.question.pack(fill="x", padx=16, pady=(2, 14))

    def _mask_card(self, p):
        card, head = self._card(p, "🛡", "② 마스킹  →  마스킹 폴더")
        self.masked_label = ctk.CTkLabel(head, text=_short(self.dirs["masked"]), font=(FONT, 11), text_color=MUT)
        self.masked_label.pack(side="left", padx=10)
        self._dir_btn(head, "masked")
        ctk.CTkButton(card, text="마스킹 실행   →   저장 + 프롬프트 복사", height=42, command=self.do_mask,
                      fg_color=ACC, hover_color=ACC_H, text_color="white",
                      font=(FONT, 13, "bold"), corner_radius=10).pack(fill="x", padx=16, pady=(8, 4))
        self.mask_saved = ctk.CTkLabel(card, text="", text_color=GOOD, font=(FONT, 11))
        self.mask_saved.pack(anchor="w", padx=18)
        self.prompt_out = ctk.CTkTextbox(card, height=130, fg_color=SUB, text_color=TXT, corner_radius=10)
        self.prompt_out.pack(fill="both", padx=16, pady=(4, 14))

    def _unmask_card(self, p):
        card, head = self._card(p, "🔓", "③ 언마스킹  →  언마스킹 폴더")
        self.unmasked_label = ctk.CTkLabel(head, text=_short(self.dirs["unmasked"]), font=(FONT, 11), text_color=MUT)
        self.unmasked_label.pack(side="left", padx=10)
        self._dir_btn(head, "unmasked")
        ctk.CTkLabel(card, text="AI 답변 붙여넣기", font=(FONT, 12), text_color=MUT).pack(anchor="w", padx=18, pady=(6, 0))
        self.answer_in = ctk.CTkTextbox(card, height=88, fg_color=SUB, text_color=TXT, corner_radius=10)
        self.answer_in.pack(fill="both", padx=16, pady=4)
        ctk.CTkButton(card, text="언마스킹 실행   →   저장", height=42, command=self.do_unmask,
                      fg_color=OK, hover_color=OK_H, text_color="white",
                      font=(FONT, 13, "bold"), corner_radius=10).pack(fill="x", padx=16, pady=(6, 4))
        self.unmask_saved = ctk.CTkLabel(card, text="", text_color=GOOD, font=(FONT, 11))
        self.unmask_saved.pack(anchor="w", padx=18)
        self.report_out = ctk.CTkTextbox(card, height=88, fg_color=SUB, text_color=TXT, corner_radius=10)
        self.report_out.pack(fill="both", padx=16, pady=(4, 14))

    # ---- 동작 ----

    def refresh_raw_list(self):
        for w in self.file_box.winfo_children():
            w.destroy()
        self.file_buttons = {}
        raw = Path(self.dirs["raw"])
        files = sorted(p.name for p in raw.glob("*.csv"))
        if not files:
            ctk.CTkLabel(self.file_box, text=f"원본 폴더에 CSV가 없습니다 — {raw} 에 넣고 새로고침",
                         text_color=MUT, font=(FONT, 11)).pack(anchor="w", padx=10, pady=8)
            self.set_status("원본 폴더에 CSV가 없습니다.")
            return
        for name in files:
            b = ctk.CTkButton(self.file_box, text="  📄  " + name, anchor="w", height=30,
                              fg_color="transparent", hover_color=BRD, text_color=TXT, font=(FONT, 12),
                              command=lambda n=name: self.select_file(n))
            b.pack(fill="x", padx=6, pady=2)
            self.file_buttons[name] = b

    def select_file(self, name):
        for n, b in self.file_buttons.items():
            b.configure(fg_color=ACC if n == name else "transparent")
        path = Path(self.dirs["raw"]) / name
        try:
            self.fieldnames, self.rows = engine.read_csv(path)
        except Exception as e:
            messagebox.showerror("읽기 실패", str(e))
            return
        self.stem, self.mapping = path.stem, None
        self._populate_columns()
        self.set_status(f"선택: {name} ({len(self.rows)}행). 컬럼 체크 후 질문 입력 → 마스킹.")

    def _populate_columns(self):
        for w in self.cols_frame.winfo_children():
            w.destroy()
        self.mask_vars, self.num_vars = {}, {}
        name_cols, number_cols = engine.suggest_roles(self.fieldnames, self.rows)

        hdr = ctk.CTkFrame(self.cols_frame, fg_color="transparent")
        hdr.pack(fill="x")
        ctk.CTkLabel(hdr, text="컬럼", width=210, anchor="w", font=(FONT, 11, "bold"), text_color=MUT).pack(side="left", padx=(4, 0))
        ctk.CTkLabel(hdr, text="가릴", width=70, font=(FONT, 11, "bold"), text_color=MUT).pack(side="left")
        ctk.CTkLabel(hdr, text="숫자", width=70, font=(FONT, 11, "bold"), text_color=MUT).pack(side="left")
        for col in self.fieldnames:
            row = ctk.CTkFrame(self.cols_frame, fg_color="transparent")
            row.pack(fill="x", pady=1)
            mv = tk.BooleanVar(value=col in name_cols)
            nv = tk.BooleanVar(value=col in number_cols)
            self.mask_vars[col], self.num_vars[col] = mv, nv
            ctk.CTkLabel(row, text=col, width=210, anchor="w", text_color=TXT, font=(FONT, 12)).pack(side="left", padx=(4, 0))
            ctk.CTkCheckBox(row, text="", width=70, variable=mv, onvalue=True, offvalue=False,
                            fg_color=ACC, hover_color=ACC_H,
                            command=lambda c=col: self._excl(c, "mask")).pack(side="left")
            ctk.CTkCheckBox(row, text="", width=70, variable=nv, onvalue=True, offvalue=False,
                            fg_color=OK, hover_color=OK_H,
                            command=lambda c=col: self._excl(c, "num")).pack(side="left")

    def _excl(self, col, which):
        """가릴/숫자는 동시 선택 불가 — 하나 켜면 다른 쪽을 끈다."""
        if which == "mask" and self.mask_vars[col].get():
            self.num_vars[col].set(False)
        elif which == "num" and self.num_vars[col].get():
            self.mask_vars[col].set(False)

    def change_dir(self, key):
        chosen = filedialog.askdirectory(title="폴더 선택", initialdir=self.dirs[key])
        if not chosen:
            return
        self.dirs[key] = chosen
        Path(chosen).mkdir(parents=True, exist_ok=True)
        save_dirs(self.dirs)
        {"raw": self.raw_label, "masked": self.masked_label,
         "unmasked": self.unmasked_label}[key].configure(text=_short(chosen))
        if key == "raw":
            self.refresh_raw_list()

    def do_mask(self):
        if not self.rows:
            messagebox.showwarning("안내", "원본 폴더에서 CSV를 선택하세요.")
            return
        q = self.question.get("1.0", "end").strip()
        if not q:
            messagebox.showwarning("안내", "질문을 입력하세요.")
            return
        name_cols = [c for c in self.fieldnames if self.mask_vars.get(c) and self.mask_vars[c].get()]
        number_cols = [c for c in self.fieldnames if self.num_vars.get(c) and self.num_vars[c].get()]
        if not name_cols and not number_cols:
            messagebox.showwarning("안내", "가릴 컬럼이나 숫자 컬럼을 하나 이상 체크하세요.")
            return
        try:
            masked, self.mapping = engine.mask_rows(self.fieldnames, self.rows, name_cols, number_cols)
        except ValueError as e:
            messagebox.showerror("마스킹 오류", str(e))
            return
        masked_csv = engine.rows_to_csv(self.fieldnames, masked)
        out_csv = Path(self.dirs["masked"]) / f"{self.stem}_마스킹.csv"
        out_csv.write_text(masked_csv, encoding="utf-8-sig")
        engine.save_mapping(self.mapping, KEYS_DIR / f"{self.stem}.map.json")
        prompt = engine.build_prompt(q, masked_csv)
        self.prompt_out.delete("1.0", "end")
        self.prompt_out.insert("1.0", prompt)
        self._copy(prompt)
        self.mask_saved.configure(text=f"✓ 저장: {out_csv.name}   (+프롬프트 복사됨)")
        self.set_status("마스킹 완료. 프롬프트 복사됨 — AI에 붙여넣으세요(Ctrl+V).")

    def do_unmask(self):
        answer = self.answer_in.get("1.0", "end").strip()
        if not answer:
            messagebox.showwarning("안내", "AI 답변을 붙여넣으세요.")
            return
        mapping = self.mapping
        if mapping is None and self.stem:
            sidecar = KEYS_DIR / f"{self.stem}.map.json"
            if sidecar.exists():
                mapping = engine.load_mapping(sidecar)
        if mapping is None:
            messagebox.showwarning("안내", "먼저 마스킹을 하세요(복원 키가 없습니다).")
            return
        restored = engine.unmask_text(answer, mapping)
        out = Path(self.dirs["unmasked"]) / f"{self.stem or 'result'}_언마스킹.txt"
        out.write_text(restored, encoding="utf-8")
        self.report_out.delete("1.0", "end")
        self.report_out.insert("1.0", restored)
        self.unmask_saved.configure(text=f"✓ 저장: {out.name}")
        self.set_status("언마스킹 완료. 이름은 원래대로, 숫자는 변형값(순위용). 언마스킹 폴더에 저장됨.")

    def _copy(self, text):
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.root.update()

    def set_status(self, msg):
        self.status.configure(text=msg)


def main():
    ctk.set_appearance_mode("dark")
    root = ctk.CTk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
