#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
네이버 블로그 크롤링 GUI 애플리케이션

이 애플리케이션은 네이버 블로그 크롤링을 위한 GUI 인터페이스를 제공합니다.

AI 지침(멀티라인)은 스크립트 폴더의 ai_guidelines.txt 에 저장·로드됩니다.
검색 키워드·크롤 개수·API 제공자·모델·글작성 소스 폴더는 gui_preferences.json 에 저장되어 다음 실행 시 복원됩니다.
입력·선택 변경 시 곧바로(또는 지침은 잠시 후) 자동 저장됩니다.
AI 글작성 API 호출 성공 횟수는 api_usage_stats.json 에 누적됩니다.
네이버·OpenAI·Gemini 등 API 키는 프로젝트 폴더의 .env 파일에 넣으면 자동으로 읽습니다.
"""

__version__ = "1.1.0"

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import json
import threading
import os
import sys
import traceback
import webbrowser
import re
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path

# 스크립트가 있는 폴더를 모듈 검색 경로에 추가 (다른 경로에서 실행해도 동일 폴더의 모듈을 찾을 수 있도록)
_script_dir = Path(__file__).resolve().parent
if str(_script_dir) not in sys.path:
    sys.path.insert(0, str(_script_dir))

# AI 지침 저장 경로 (UTF-8 텍스트)
AI_GUIDELINES_PATH = _script_dir / "ai_guidelines.txt"
# GUI 검색·크롤 개수·API 제공자·소스 폴더
GUI_PREFERENCES_PATH = _script_dir / "gui_preferences.json"
OPENAI_USAGE_URL = "https://platform.openai.com/settings/organization/usage"

# blogcontentsClawring.py에서 필요한 함수들 import
try:
    from blogcontentsClawring import (
        get_blog_posts_by_keyword,
        crawl_multiple_posts,
        get_result_dir,
        load_project_dotenv,
    )
    from blog_ai_complete import (
        OPENAI_MODEL_CHOICES,
        GEMINI_MODEL_CHOICES,
        count_distinct_txt_parent_folders,
        process_folder_combined,
        process_session_txt_paths_combined,
        default_crawl_txt_folder,
        list_txt_files_in_folder,
        get_blog_api_usage_stats,
    )
except ImportError as e:
    err_msg = f"blogcontentsClawring.py를 불러올 수 없습니다.\n\n{e}"
    print(err_msg, file=sys.stderr)
    try:
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("오류", err_msg)
    except Exception:
        pass
    sys.exit(1)
except Exception as e:
    err_msg = f"blogcontentsClawring 로드 중 오류:\n\n{e}"
    traceback.print_exc()
    try:
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("오류", err_msg)
    except Exception:
        pass
    sys.exit(1)


class BlogCrawlerGUI:
    """네이버 블로그 크롤링 GUI 클래스"""

    def __init__(self, root):
        self.root = root
        self.root.title(f"네이버 블로그 크롤링 도구 v{__version__}")
        self.root.geometry("1200x1000")
        self.root.minsize(720, 640)
        self.root.resizable(True, True)

        # 아이콘 설정 (선택사항)
        try:
            self.root.iconbitmap("icon.ico")
        except:
            pass

        self.create_widgets()
        self.center_window()

    def create_widgets(self):
        """GUI 위젯 생성"""
        # 메인 프레임
        main_frame = ttk.Frame(self.root, padding="20")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

        # 제목
        title_label = ttk.Label(main_frame, text=f"네이버 블로그 크롤링 도구 v{__version__}",
                               font=("Arial", 16, "bold"))
        title_label.grid(row=0, column=0, columnspan=2, pady=(0, 20))

        # 키워드 입력 섹션
        keyword_frame = ttk.LabelFrame(main_frame, text="검색 설정", padding="10")
        keyword_frame.grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N), pady=(0, 15), padx=(0, 12))

        ttk.Label(keyword_frame, text="키워드(콤마로 구분):").grid(row=0, column=0, sticky=tk.W, pady=5)
        self.keyword_var = tk.StringVar()
        self.keyword_entry = ttk.Entry(keyword_frame, textvariable=self.keyword_var, width=40)
        self.keyword_entry.grid(row=0, column=1, sticky=(tk.W, tk.E), padx=(10, 0), pady=5)

        ttk.Label(keyword_frame, text="크롤링할 갯수:").grid(row=1, column=0, sticky=tk.W, pady=5)
        self.count_var = tk.IntVar(value=5)
        self.count_spinbox = tk.Spinbox(keyword_frame, from_=1, to=50, textvariable=self.count_var, width=10)
        self.count_spinbox.grid(row=1, column=1, sticky=tk.W, padx=(10, 0), pady=5)

        # AI 설정 (지침 · 프로바이더 · 글작성 소스 폴더)
        ai_frame = ttk.LabelFrame(main_frame, text="AI 글작성", padding="10")
        ai_frame.grid(row=2, column=0, sticky=(tk.W, tk.E, tk.N), pady=(0, 12), padx=(0, 12))

        ttk.Label(ai_frame, text="API 제공자:").grid(row=0, column=0, sticky=tk.W, pady=2)
        self.ai_provider_var = tk.StringVar(value="auto")
        self.ai_provider_combo = ttk.Combobox(
            ai_frame,
            textvariable=self.ai_provider_var,
            values=("auto", "openai", "gemini"),
            state="readonly",
            width=14,
        )
        self.ai_provider_combo.grid(row=0, column=1, sticky=tk.W, padx=(8, 0), pady=2)
        ttk.Label(
            ai_frame,
            text="(auto: OPENAI_API_KEY 우선, 없으면 GEMINI_API_KEY · 환경변수 BLOG_AI_PROVIDER로도 지정 가능)",
            wraplength=520,
        ).grid(row=0, column=2, sticky=tk.W, padx=(10, 0), pady=2)

        ttk.Label(ai_frame, text="OpenAI 모델:").grid(row=1, column=0, sticky=tk.W, pady=2)
        self.openai_model_var = tk.StringVar(value=OPENAI_MODEL_CHOICES[0])
        self.openai_model_combo = ttk.Combobox(
            ai_frame,
            textvariable=self.openai_model_var,
            values=OPENAI_MODEL_CHOICES,
            state="readonly",
            width=22,
        )
        self.openai_model_combo.grid(row=1, column=1, sticky=tk.W, padx=(8, 0), pady=2)
        self.openai_model_hint_label = ttk.Label(
            ai_frame,
            text="(OpenAI·auto에서 OpenAI 사용 시 적용)",
            wraplength=520,
        )
        self.openai_model_hint_label.grid(row=1, column=2, sticky=tk.W, padx=(10, 0), pady=2)

        ttk.Label(ai_frame, text="Gemini 모델:").grid(row=2, column=0, sticky=tk.W, pady=2)
        self.gemini_model_var = tk.StringVar(value=GEMINI_MODEL_CHOICES[0])
        self.gemini_model_combo = ttk.Combobox(
            ai_frame,
            textvariable=self.gemini_model_var,
            values=GEMINI_MODEL_CHOICES,
            state="readonly",
            width=22,
        )
        self.gemini_model_combo.grid(row=2, column=1, sticky=tk.W, padx=(8, 0), pady=2)
        self.gemini_model_hint_label = ttk.Label(
            ai_frame,
            text="(Gemini·auto에서 Gemini 사용 시 적용)",
            wraplength=520,
        )
        self.gemini_model_hint_label.grid(row=2, column=2, sticky=tk.W, padx=(10, 0), pady=2)

        self.api_usage_stats_var = tk.StringVar(value="")
        usage_block = ttk.Frame(ai_frame)
        usage_block.grid(row=3, column=0, columnspan=3, sticky=tk.W, pady=(4, 2))
        ttk.Label(usage_block, textvariable=self.api_usage_stats_var, wraplength=700).pack(
            anchor=tk.W
        )
        self._openai_usage_link = tk.Label(
            usage_block,
            text=OPENAI_USAGE_URL,
            fg="#0b57d0",
            cursor="hand2",
            font=("Segoe UI", 9, "underline"),
        )
        self._openai_usage_link.pack(anchor=tk.W, pady=(4, 0))
        self._openai_usage_link.bind(
            "<Button-1>",
            lambda _e: webbrowser.open(OPENAI_USAGE_URL),
        )

        ttk.Label(ai_frame, text="지침(프롬프트):").grid(row=4, column=0, sticky=(tk.N, tk.W), pady=(8, 2))
        self.guidelines_text = tk.Text(ai_frame, height=5, width=60, wrap=tk.WORD)
        self.guidelines_text.grid(row=4, column=1, columnspan=2, sticky=(tk.W, tk.E), padx=(8, 0), pady=(8, 2))
        self.guidelines_text.bind("<KeyRelease>", self._schedule_guidelines_autosave)

        src_row = ttk.Frame(ai_frame)
        src_row.grid(row=5, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=(6, 0))
        ttk.Label(src_row, text="「글작성하기」 txt 소스:").pack(side=tk.LEFT)
        self.pick_folder_button = ttk.Button(src_row, text="폴더 선택", command=self.pick_ai_source_folder)
        self.pick_folder_button.pack(side=tk.LEFT, padx=(8, 0))
        self.clear_folder_button = ttk.Button(src_row, text="기본으로", command=self.clear_ai_source_folder)
        self.clear_folder_button.pack(side=tk.LEFT, padx=(6, 0))
        self.ai_source_desc_var = tk.StringVar()
        self.ai_source_desc_label = ttk.Label(src_row, textvariable=self.ai_source_desc_var, wraplength=480)
        self.ai_source_desc_label.pack(side=tk.LEFT, padx=(10, 0), fill=tk.X, expand=True)
        ai_frame.columnconfigure(2, weight=1)

        # 버튼 프레임
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=3, column=0, pady=(10, 14), padx=(0, 12), sticky=tk.W)

        self.start_button = ttk.Button(button_frame, text="크롤링 시작",
                                     command=self.start_crawl_only, style="Accent.TButton")
        self.start_button.grid(row=0, column=0, padx=(0, 8))

        self.automation_button = ttk.Button(button_frame, text="자동화", command=self.start_automation_crawl)
        self.automation_button.grid(row=0, column=1, padx=(0, 8))

        self.ai_write_button = ttk.Button(button_frame, text="글작성하기", command=self.start_ai_write)
        self.ai_write_button.grid(row=0, column=2, padx=(0, 8))

        self.stop_button = ttk.Button(button_frame, text="중지", command=self.stop_crawling, state="disabled")
        self.stop_button.grid(row=0, column=3, padx=(0, 8))

        self.open_result_button = ttk.Button(button_frame, text="결과 폴더 열기",
                                          command=self.open_result_folder, state="disabled")
        self.open_result_button.grid(row=0, column=4)

        # 진행바 (왼쪽 열 하단)
        progress_frame = ttk.LabelFrame(main_frame, text="진행 상황", padding="10")
        progress_frame.grid(row=4, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 10), padx=(0, 12))

        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(progress_frame, variable=self.progress_var, maximum=100)
        self.progress_bar.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=0)

        # 로그 (오른쪽 열 전체 높이)
        log_frame = ttk.LabelFrame(main_frame, text="로그", padding="10")
        log_frame.grid(
            row=1,
            column=1,
            rowspan=4,
            sticky=(tk.W, tk.E, tk.N, tk.S),
            pady=(0, 10),
        )

        self.log_text = tk.Text(log_frame, height=24, wrap=tk.WORD, state="disabled")
        scrollbar = ttk.Scrollbar(log_frame, orient=tk.VERTICAL, command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=scrollbar.set)

        self.log_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))

        # 상태 표시줄
        self.status_var = tk.StringVar()
        self.status_var.set(f"준비 완료 | v{__version__}")
        status_bar = ttk.Label(main_frame, textvariable=self.status_var, relief=tk.SUNKEN, anchor=tk.W)
        status_bar.grid(row=5, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 0))

        # 그리드 설정
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=2)
        main_frame.rowconfigure(4, weight=1)
        keyword_frame.columnconfigure(1, weight=1)
        progress_frame.columnconfigure(0, weight=1)
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)

        # 스타일 설정
        style = ttk.Style()
        style.configure("Accent.TButton", font=("Arial", 10, "bold"))

        # 단축키 설정
        self.root.bind('<Return>', lambda e: self.start_crawl_only())
        self.root.bind('<Escape>', lambda e: self.stop_crawling())

        # 크롤링 / AI 상태
        self.is_crawling = False
        self.ai_busy = False
        self.crawl_thread = None
        self.ai_thread = None
        self._pending_auto_ai = False
        self._guidelines_snapshot = ""
        self._provider_snapshot = "auto"
        self._openai_model_snapshot = OPENAI_MODEL_CHOICES[0]
        self._gemini_model_snapshot = GEMINI_MODEL_CHOICES[0]
        self.ai_custom_folder = None
        self.total_posts = 0
        self.completed_posts = 0
        self.current_post_index = 0
        self.total_delay_seconds = 0.0
        self._guidelines_autosave_after_id = None
        self._progress_context = "idle"

        self._prefs_loading = False
        self._load_guidelines_from_disk()
        self.refresh_ai_source_description()
        self._load_gui_preferences()
        self._bind_gui_preferences_traces()
        self._bind_selection_autosave()
        self._sync_provider_dependent_widgets()
        self.refresh_api_usage_display()

    class _GuiLogStream:
        """print 출력을 GUI 로그로 전달하는 스트림"""
        def __init__(self, callback):
            self.callback = callback
            self.buffer = ""

        def write(self, text):
            if not text:
                return
            self.buffer += text.replace("\r\n", "\n")
            while "\n" in self.buffer:
                line, self.buffer = self.buffer.split("\n", 1)
                if line.strip():
                    self.callback(line)

        def flush(self):
            if self.buffer.strip():
                self.callback(self.buffer.strip())
            self.buffer = ""

    def center_window(self):
        """윈도우를 화면 중앙에 배치"""
        self.root.update_idletasks()
        width = self.root.winfo_width()
        height = self.root.winfo_height()
        x = (self.root.winfo_screenwidth() // 2) - (width // 2)
        y = (self.root.winfo_screenheight() // 2) - (height // 2)
        self.root.geometry(f'{width}x{height}+{x}+{y}')

    def log_message(self, message):
        """로그 메시지 추가"""
        if threading.current_thread() is not threading.main_thread():
            self.root.after(0, self.log_message, message)
            return
        self.log_text.config(state="normal")
        self.log_text.insert(tk.END, message + "\n")
        self.log_text.see(tk.END)
        self.log_text.config(state="disabled")
        self.root.update_idletasks()

    def _apply_main_progress(self, pct: float, status_text: str = ""):
        """메인 스레드에서 진행률·상태 갱신(다른 스레드에서는 after로 위임)."""
        if threading.current_thread() is not threading.main_thread():
            self.root.after(0, lambda: self._apply_main_progress(pct, status_text))
            return
        self.progress_var.set(max(0.0, min(100.0, pct)))
        if status_text:
            self.status_var.set(status_text)

    def _sync_provider_dependent_widgets(self):
        """API 제공자에 따라 사용하지 않는 모델 콤보는 비활성·안내 문구 표시."""
        if self._prefs_loading:
            return
        if self.is_crawling or self.ai_busy:
            return
        prov = (self.ai_provider_var.get() or "auto").strip().lower()
        if prov == "openai":
            self.openai_model_combo.config(state="readonly")
            self.gemini_model_combo.config(state="disabled")
            self.openai_model_hint_label.config(text="(이번 글작성에 사용)")
            self.gemini_model_hint_label.config(
                text="(미사용 — 제공자가 OpenAI 입니다)"
            )
        elif prov == "gemini":
            self.openai_model_combo.config(state="disabled")
            self.gemini_model_combo.config(state="readonly")
            self.openai_model_hint_label.config(
                text="(미사용 — 제공자가 Gemini 입니다)"
            )
            self.gemini_model_hint_label.config(text="(이번 글작성에 사용)")
        else:
            self.openai_model_combo.config(state="readonly")
            self.gemini_model_combo.config(state="readonly")
            self.openai_model_hint_label.config(
                text="(auto: 키가 있으면 OpenAI 우선, 없으면 Gemini)"
            )
            self.gemini_model_hint_label.config(
                text="(auto: Gemini 사용 시 적용)"
            )

    def update_progress_display(self):
        """진행률/딜레이 정보를 프로그래스바와 상태바에 반영"""
        if threading.current_thread() is not threading.main_thread():
            self.root.after(0, self.update_progress_display)
            return

        if self._progress_context in ("ai_only", "automation_ai"):
            return

        if self.total_posts > 0:
            ratio = self.completed_posts / self.total_posts
            if self._progress_context == "automation_crawl":
                percent = ratio * 85.0
            else:
                percent = ratio * 100.0
            self.progress_var.set(percent)
            self.status_var.set(
                f"진행 {self.completed_posts}/{self.total_posts} | 누적 딜레이 {self.total_delay_seconds:.2f}초"
            )

    def process_crawler_log_line(self, line):
        """크롤러 출력 로그를 UI에 표시하고 진행 상태를 파싱"""
        self.log_message(line)

        start_match = re.search(r"\[(\d+)\s*/\s*(\d+)\]\s*크롤링 시작", line)
        if start_match:
            self.current_post_index = int(start_match.group(1))
            self.total_posts = int(start_match.group(2))
            self.completed_posts = max(self.completed_posts, self.current_post_index - 1)
            self.update_progress_display()
            return

        delay_match = re.search(r"\[POST_DELAY\].*?([0-9]+(?:\.[0-9]+)?)초", line)
        if delay_match:
            self.total_delay_seconds += float(delay_match.group(1))
            self.update_progress_display()
            return

        if ("✓ 성공:" in line) or ("✗ 실패:" in line):
            if self.current_post_index > 0:
                self.completed_posts = max(self.completed_posts, self.current_post_index)
                self.update_progress_display()

    def clear_log(self):
        """로그 영역 초기화"""
        self.log_text.config(state="normal")
        self.log_text.delete(1.0, tk.END)
        self.log_text.config(state="disabled")

    def parse_keywords(self, raw_keywords: str):
        """콤마(,)로 구분된 키워드 문자열을 리스트로 변환"""
        keywords = [kw.strip() for kw in raw_keywords.split(",") if kw.strip()]
        # 중복 키워드 제거 (입력 순서 유지)
        unique_keywords = list(dict.fromkeys(keywords))
        return unique_keywords

    def _keyword_preview(self, keywords):
        keyword_preview = ", ".join(keywords)
        if len(keyword_preview) > 70:
            keyword_preview = f"{keyword_preview[:67]}..."
        return keyword_preview

    def _parse_keywords_count(self):
        """검증만 수행. 실패 시 None."""
        raw_keywords = self.keyword_var.get().strip()
        count = self.count_var.get()
        keywords = self.parse_keywords(raw_keywords)
        if not keywords:
            messagebox.showwarning("입력 오류", "키워드를 입력해주세요.\n예: 키워드1, 키워드2")
            self.keyword_entry.focus()
            return None
        if not (1 <= count <= 50):
            messagebox.showwarning("입력 오류", "크롤링 갯수는 1-50 사이로 입력해주세요.")
            return None
        return keywords, count

    def _snapshot_guidelines_and_provider(self):
        self._guidelines_snapshot = self.guidelines_text.get("1.0", tk.END).strip()
        self._provider_snapshot = (self.ai_provider_var.get() or "auto").strip()
        self._openai_model_snapshot = (
            (self.openai_model_var.get() or "").strip() or OPENAI_MODEL_CHOICES[0]
        )
        self._gemini_model_snapshot = (
            (self.gemini_model_var.get() or "").strip() or GEMINI_MODEL_CHOICES[0]
        )

    def _load_guidelines_from_disk(self):
        try:
            if AI_GUIDELINES_PATH.is_file():
                text = AI_GUIDELINES_PATH.read_text(encoding="utf-8")
                self.guidelines_text.delete("1.0", tk.END)
                self.guidelines_text.insert("1.0", text)
        except Exception as e:
            self.log_message(f"지침 파일 로드 실패({AI_GUIDELINES_PATH}): {e}")

    def _save_guidelines_to_disk(self, silent=False):
        try:
            body = self.guidelines_text.get("1.0", tk.END).rstrip("\n")
            AI_GUIDELINES_PATH.write_text(body, encoding="utf-8")
        except Exception as e:
            if not silent:
                messagebox.showwarning("저장", f"지침 파일 저장 실패: {e}")

    def _schedule_guidelines_autosave(self, _event=None):
        if self._prefs_loading:
            return
        if self._guidelines_autosave_after_id is not None:
            try:
                self.root.after_cancel(self._guidelines_autosave_after_id)
            except tk.TclError:
                pass
        self._guidelines_autosave_after_id = self.root.after(
            600, self._run_guidelines_autosave
        )

    def _run_guidelines_autosave(self):
        self._guidelines_autosave_after_id = None
        self._save_guidelines_to_disk(silent=True)

    def _flush_guidelines_autosave(self):
        if self._guidelines_autosave_after_id is not None:
            try:
                self.root.after_cancel(self._guidelines_autosave_after_id)
            except tk.TclError:
                pass
            self._guidelines_autosave_after_id = None
        self._save_guidelines_to_disk(silent=True)

    def _load_gui_preferences(self):
        p = GUI_PREFERENCES_PATH
        if not p.is_file():
            return
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            return
        self._prefs_loading = True
        try:
            if isinstance(data.get("keywords"), str):
                self.keyword_var.set(data["keywords"])
            c = data.get("crawl_count")
            if isinstance(c, int) and 1 <= c <= 50:
                self.count_var.set(c)
            ap = data.get("ai_provider")
            if isinstance(ap, str) and ap in ("auto", "openai", "gemini"):
                self.ai_provider_var.set(ap)
            sf = data.get("ai_source_folder")
            if isinstance(sf, str) and sf.strip():
                q = Path(sf.strip())
                if q.is_dir():
                    self.ai_custom_folder = str(q.resolve())
                else:
                    self.ai_custom_folder = None
            else:
                self.ai_custom_folder = None
            self.openai_model_combo.configure(values=OPENAI_MODEL_CHOICES)
            om = data.get("openai_model")
            if isinstance(om, str) and om.strip():
                v = om.strip()
                if v in OPENAI_MODEL_CHOICES:
                    self.openai_model_var.set(v)
                else:
                    self.openai_model_var.set(OPENAI_MODEL_CHOICES[0])
            self.gemini_model_combo.configure(values=GEMINI_MODEL_CHOICES)
            gm = data.get("gemini_model")
            if isinstance(gm, str) and gm.strip():
                v = gm.strip()
                if v not in GEMINI_MODEL_CHOICES:
                    self.gemini_model_combo.configure(values=(v,) + GEMINI_MODEL_CHOICES)
                self.gemini_model_var.set(v)
        finally:
            self._prefs_loading = False
        self.refresh_ai_source_description()
        self._save_gui_preferences()
        self._sync_provider_dependent_widgets()

    def _save_gui_preferences(self):
        if self._prefs_loading:
            return
        try:
            c = int(self.count_var.get())
        except (tk.TclError, ValueError, TypeError):
            c = 5
        c = max(1, min(50, c))
        data = {
            "keywords": self.keyword_var.get(),
            "crawl_count": c,
            "ai_provider": (self.ai_provider_var.get() or "auto").strip(),
            "openai_model": (self.openai_model_var.get() or "").strip(),
            "gemini_model": (self.gemini_model_var.get() or "").strip(),
            "ai_source_folder": self.ai_custom_folder,
        }
        try:
            GUI_PREFERENCES_PATH.write_text(
                json.dumps(data, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except OSError:
            pass

    def _on_gui_preference_var_write(self, *_args):
        if self._prefs_loading:
            return
        self._save_gui_preferences()

    def _bind_gui_preferences_traces(self):
        self.keyword_var.trace_add("write", self._on_gui_preference_var_write)
        self.count_var.trace_add("write", self._on_gui_preference_var_write)
        self.ai_provider_var.trace_add("write", self._on_gui_preference_var_write)
        self.ai_provider_var.trace_add("write", self._on_ai_provider_var_changed)
        self.openai_model_var.trace_add("write", self._on_gui_preference_var_write)
        self.gemini_model_var.trace_add("write", self._on_gui_preference_var_write)

    def _on_ai_provider_var_changed(self, *_args):
        if self._prefs_loading:
            return
        self._sync_provider_dependent_widgets()

    def _bind_selection_autosave(self):
        """Spinbox/콤보 등에서 trace가 빠지는 경우를 대비해 명시적으로 저장."""
        self.keyword_entry.bind("<FocusOut>", lambda _e: self._save_gui_preferences())
        self.count_spinbox.bind("<FocusOut>", lambda _e: self._save_gui_preferences())

        def _spin_prefs_later(_evt=None):
            self.root.after(1, self._save_gui_preferences)

        self.count_spinbox.bind("<ButtonRelease-1>", _spin_prefs_later)
        for cmb in (
            self.ai_provider_combo,
            self.openai_model_combo,
            self.gemini_model_combo,
        ):
            cmb.bind("<<ComboboxSelected>>", lambda _e: self._save_gui_preferences())

    def refresh_api_usage_display(self):
        """api_usage_stats.json 기준으로 오늘/전체 호출 수 라벨 갱신."""
        if threading.current_thread() is not threading.main_thread():
            self.root.after(0, self.refresh_api_usage_display)
            return
        try:
            st = get_blog_api_usage_stats()
            today = int(st.get("today_calls", 0))
            total = int(st.get("total_calls", 0))
            dk = st.get("day_key", "")
            self.api_usage_stats_var.set(
                f"오늘 AI 글작성 API 호출: {today}회  |  누적(전체): {total}회  (기준일 {dk})"
            )
        except Exception:
            self.api_usage_stats_var.set("AI 글작성 API 호출 누적: (통계를 읽을 수 없음)")

    def refresh_ai_source_description(self):
        if self.ai_custom_folder:
            self.ai_source_desc_var.set(
                "사용자 지정 폴더(그 안의 .txt만 처리): " + self.ai_custom_folder
            )
        else:
            d = default_crawl_txt_folder()
            if d:
                self.ai_source_desc_var.set(
                    "기본: result 아래 가장 최근 크롤 키워드 폴더 → " + str(d)
                )
            else:
                self.ai_source_desc_var.set(
                    "기본: 아직 크롤 결과 폴더가 없습니다. 「폴더 선택」으로 txt가 있는 폴더를 지정하세요."
                )

    def pick_ai_source_folder(self):
        d = filedialog.askdirectory(title="AI 글작성에 사용할 txt 폴더 선택")
        if d:
            self.ai_custom_folder = d
            self.refresh_ai_source_description()
            self._save_gui_preferences()

    def clear_ai_source_folder(self):
        self.ai_custom_folder = None
        self.refresh_ai_source_description()
        self._save_gui_preferences()

    def _get_ai_txt_source_folder(self):
        if self.ai_custom_folder:
            p = Path(self.ai_custom_folder)
            if p.is_dir():
                return p.resolve()
            return None
        return default_crawl_txt_folder()

    def _set_crawl_busy_ui(self):
        self.start_button.config(state="disabled")
        self.automation_button.config(state="disabled")
        self.ai_write_button.config(state="disabled")
        self.stop_button.config(state="normal")
        self.open_result_button.config(state="disabled")
        self.keyword_entry.config(state="disabled")
        self.count_spinbox.config(state="disabled")
        self.guidelines_text.config(state="disabled")
        self.ai_provider_combo.config(state="disabled")
        self.openai_model_combo.config(state="disabled")
        self.gemini_model_combo.config(state="disabled")
        self.pick_folder_button.config(state="disabled")
        self.clear_folder_button.config(state="disabled")

    def _set_ai_busy_ui(self):
        self.start_button.config(state="disabled")
        self.automation_button.config(state="disabled")
        self.ai_write_button.config(state="disabled")
        self.stop_button.config(state="disabled")
        self.open_result_button.config(state="disabled")
        self.keyword_entry.config(state="disabled")
        self.count_spinbox.config(state="disabled")
        self.guidelines_text.config(state="disabled")
        self.ai_provider_combo.config(state="disabled")
        self.openai_model_combo.config(state="disabled")
        self.gemini_model_combo.config(state="disabled")
        self.pick_folder_button.config(state="disabled")
        self.clear_folder_button.config(state="disabled")

    def start_crawl_only(self):
        """크롤링만 수행"""
        if self.is_crawling or self.ai_busy:
            return
        parsed = self._parse_keywords_count()
        if not parsed:
            return
        keywords, count = parsed
        preview = self._keyword_preview(keywords)
        if not messagebox.askyesno(
            "확인",
            f"키워드 {len(keywords)}개({preview})로\n각 키워드당 {count}개의 블로그를 크롤링하시겠습니까?",
        ):
            return
        self._pending_auto_ai = False
        self._begin_crawl_thread(keywords, count)

    def start_automation_crawl(self):
        """크롤링 완료 후 같은 세션에서 저장된 txt에 대해 AI 글작성까지 연속 실행"""
        if self.is_crawling or self.ai_busy:
            return
        parsed = self._parse_keywords_count()
        if not parsed:
            return
        keywords, count = parsed
        preview = self._keyword_preview(keywords)
        if not messagebox.askyesno(
            "자동화 확인",
            f"키워드 {len(keywords)}개({preview}), 각 {count}건 크롤링 후\n"
            f"이번에 저장된 txt를 키워드 폴더별로 묶어 AI로 블로그 글(.md)을 작성합니다.\n"
            f"(폴더당 원문 txt를 통합한 완성 글 1편)\n계속하시겠습니까?",
        ):
            return
        self._pending_auto_ai = True
        self._begin_crawl_thread(keywords, count)

    def _begin_crawl_thread(self, keywords, count):
        self._save_guidelines_to_disk()
        self._save_gui_preferences()
        self._snapshot_guidelines_and_provider()
        self._progress_context = "automation_crawl" if self._pending_auto_ai else "crawl"
        self.is_crawling = True
        self._set_crawl_busy_ui()
        self.status_var.set("크롤링 준비 중...")
        self.progress_var.set(0)
        self.clear_log()
        self.total_posts = 0
        self.completed_posts = 0
        self.current_post_index = 0
        self.total_delay_seconds = 0.0
        self.crawl_thread = threading.Thread(target=self.run_crawling, args=(keywords, count))
        self.crawl_thread.daemon = True
        self.crawl_thread.start()

    def start_ai_write(self):
        """저장된 크롤 txt만 읽어 AI로 md 저장 (진행 중 API 중단은 미지원 — 버튼 비활성화)"""
        if self.is_crawling or self.ai_busy:
            return
        self._save_guidelines_to_disk()
        folder = self._get_ai_txt_source_folder()
        if not folder:
            messagebox.showwarning(
                "폴더 없음",
                "처리할 폴더를 찾을 수 없습니다.\n「폴더 선택」으로 txt가 있는 폴더를 지정하거나, 먼저 크롤링하세요.",
            )
            return
        txts = list_txt_files_in_folder(folder)
        if not txts:
            messagebox.showwarning("txt 없음", f"선택된 폴더에 .txt 파일이 없습니다.\n{folder}")
            return
        if not messagebox.askyesno(
            "확인",
            f"폴더 내 {len(txts)}개의 .txt 원문을 모두 반영해 AI로 블로그 글 1편을 작성합니다.\n"
            f"완성본(.md)은 선택한 폴더에 바로 저장되며,\n"
            f"파일명 끝에 날짜·시간이 붙습니다(중복 방지).",
        ):
            return
        self._snapshot_guidelines_and_provider()
        self._save_gui_preferences()
        paths = [str(p) for p in txts]
        self._progress_context = "ai_only"
        self.ai_busy = True
        self._set_ai_busy_ui()
        self.progress_var.set(0)
        self.status_var.set("AI 글작성 준비 중…")
        self.clear_log()
        self.log_message(f"소스 폴더: {folder}")
        self.log_message(f"처리 대상 txt: {len(paths)}개 (통합 1편 생성)")
        self.ai_thread = threading.Thread(
            target=self._run_ai_worker, args=(folder, paths)
        )
        self.ai_thread.daemon = True
        self.ai_thread.start()

    def _run_ai_worker(self, folder, paths):
        load_project_dotenv()
        try:
            prov = self._provider_snapshot or "auto"

            def log(msg):
                self.log_message(msg)

            def prog(pct: float, msg: str):
                self.root.after(
                    0,
                    lambda p=pct, m=msg: self._apply_main_progress(p, f"글작성 · {m}"),
                )

            fpath = folder if isinstance(folder, Path) else Path(folder)
            saved = process_folder_combined(
                fpath,
                paths,
                self._guidelines_snapshot,
                log=log,
                provider=prov,
                openai_model=self._openai_model_snapshot,
                gemini_model=self._gemini_model_snapshot,
                detail_log=log,
                progress=prog,
            )
            self.root.after(
                0,
                lambda s=saved, n=len(paths): self._ai_write_finished_single(s, n),
            )
        except Exception as e:
            err = f"AI 글작성 중 오류: {e}"
            self.log_message(err)
            traceback.print_exc()
            self.root.after(0, lambda m=err: self._ai_write_failed(m))

    def _ai_write_finished_single(self, saved_path, n_txts):
        self.ai_busy = False
        self.refresh_api_usage_display()
        self.status_var.set(f"AI 글작성 종료 | v{__version__}")
        self.open_result_button.config(state="normal")
        if saved_path:
            messagebox.showinfo(
                "완료",
                f"크롤링 원문 txt {n_txts}개를 통합한 블로그 글 1편이 저장되었습니다.\n\n{saved_path}",
            )
        else:
            messagebox.showwarning(
                "실패",
                "AI 글작성이 완료되지 않았습니다.\n로그의 오류 메시지를 확인하세요.",
            )
        self.reset_ui()

    def _ai_write_failed(self, message):
        self.ai_busy = False
        messagebox.showerror("오류", message)
        self.reset_ui()

    def stop_crawling(self):
        """크롤링 중지 (AI 글작성 단계는 중지 버튼 없음)"""
        if self.is_crawling:
            self.is_crawling = False
            self._pending_auto_ai = False
            self.status_var.set("크롤링 중지 중...")
            self.log_message("사용자에 의해 크롤링이 중지되었습니다.")

    def run_crawling(self, keywords, count):
        """크롤링 실행 (별도 스레드에서 실행)"""
        session_txt_paths = []
        try:
            load_project_dotenv()
            gui_stream = self._GuiLogStream(self.process_crawler_log_line)
            any_success = False

            for keyword_index, keyword in enumerate(keywords, 1):
                if not self.is_crawling:
                    break

                self.root.after(0, self.status_var.set, f"키워드 검색 중... ({keyword_index}/{len(keywords)})")
                self.log_message(f"\n=== [{keyword_index}/{len(keywords)}] 키워드 '{keyword}' 시작 ===")
                self.log_message(f"키워드 '{keyword}'로 블로그 검색을 시작합니다...")

                with redirect_stdout(gui_stream), redirect_stderr(gui_stream):
                    post_urls = get_blog_posts_by_keyword(keyword, count)

                if not post_urls:
                    self.log_message(f"'{keyword}' 키워드로 검색된 블로그가 없습니다. 다음 키워드로 이동합니다.")
                    continue

                any_success = True
                self.total_posts = len(post_urls)
                self.completed_posts = 0
                self.current_post_index = 0
                self.progress_var.set(0)
                self.update_progress_display()
                self.log_message(f"검색 완료: {len(post_urls)}개의 블로그를 찾았습니다.")
                for i, url in enumerate(post_urls, 1):
                    self.log_message(f"  {i}. {url}")

                with redirect_stdout(gui_stream), redirect_stderr(gui_stream):
                    saved_list, _out_dir = crawl_multiple_posts(post_urls, keyword)
                session_txt_paths.extend(saved_list)

            if not self.is_crawling:
                self.log_message("[자동화] 사용자 중지로 AI 글작성 단계는 실행하지 않습니다.")
                self._pending_auto_ai = False
                self.root.after(0, self.reset_ui)
                return

            if not any_success:
                self.root.after(0, lambda: messagebox.showwarning("검색 결과", "입력한 키워드들로 검색된 블로그가 없습니다."))
                self._pending_auto_ai = False
                self.root.after(0, self.reset_ui)
                return

            do_auto = self._pending_auto_ai
            self._pending_auto_ai = False

            if do_auto:
                self.log_message("\n=== [자동화] AI 글작성 단계 시작 ===")
                if not session_txt_paths:
                    self.log_message("[자동화] 저장된 txt가 없어 AI 글작성을 건너뜁니다.")
                else:
                    try:
                        prov = self._provider_snapshot or "auto"

                        def log_ai(msg):
                            self.log_message(msg)

                        n_folders = count_distinct_txt_parent_folders(session_txt_paths)

                        def _enter_automation_ai_phase():
                            self._progress_context = "automation_ai"
                            self._apply_main_progress(
                                85.0,
                                f"자동화 · AI 글작성 시작 (폴더 {n_folders}개)",
                            )

                        self.root.after(0, _enter_automation_ai_phase)

                        def progress_factory(fi: int, tf: int):
                            def prog(pct: float, msg: str) -> None:
                                lo = 85.0 + 15.0 * (fi - 1) / max(tf, 1)
                                hi = 85.0 + 15.0 * fi / max(tf, 1)
                                mapped = lo + (hi - lo) * (pct / 100.0)
                                st = f"자동화 · AI · 폴더 {fi}/{tf} · {msg}"
                                self.root.after(
                                    0,
                                    lambda u=mapped, s=st: self._apply_main_progress(u, s),
                                )

                            return prog

                        def folder_done(done: int, total: int, name: str) -> None:
                            pct = 85.0 + 15.0 * done / max(total, 1)
                            st = f"자동화 · AI 완료 {done}/{total} · {name}"
                            self.root.after(
                                0,
                                lambda u=pct, s=st: self._apply_main_progress(u, s),
                            )

                        process_session_txt_paths_combined(
                            session_txt_paths,
                            self._guidelines_snapshot,
                            log=log_ai,
                            provider=prov,
                            openai_model=self._openai_model_snapshot,
                            gemini_model=self._gemini_model_snapshot,
                            detail_log=log_ai,
                            progress_factory=progress_factory,
                            folder_progress=folder_done,
                        )
                    except Exception as e:
                        self.log_message(f"[자동화] AI 단계 전체 오류: {e}")
                        traceback.print_exc()
                self.root.after(0, self.automation_all_completed)
            else:
                self.root.after(0, self.crawling_completed)

        except Exception as e:
            error_msg = f"크롤링 중 오류 발생: {str(e)}"
            self.log_message(error_msg)
            self._pending_auto_ai = False
            self.root.after(0, lambda: messagebox.showerror("오류", error_msg))
            self.root.after(0, self.reset_ui)

    def crawling_completed(self):
        """크롤링만 완료 처리"""
        self._progress_context = "idle"
        self.completed_posts = max(self.completed_posts, self.total_posts)
        self.progress_var.set(100)
        self.status_var.set(f"크롤링 완료 | 총 딜레이 {self.total_delay_seconds:.2f}초")
        self.log_message("\n크롤링이 완료되었습니다!")
        self.log_message(f"총 누적 딜레이: {self.total_delay_seconds:.2f}초")
        self.log_message("결과 폴더를 확인해주세요.")
        self.open_result_button.config(state="normal")
        messagebox.showinfo("완료", "블로그 크롤링이 완료되었습니다!\n\n결과 폴더 열기 버튼을 클릭하여 결과를 확인하세요.")
        self.reset_ui()

    def automation_all_completed(self):
        """크롤링 + 자동 AI 글작성 후"""
        self._progress_context = "idle"
        self.refresh_api_usage_display()
        self.completed_posts = max(self.completed_posts, self.total_posts)
        self.progress_var.set(100)
        self.status_var.set(f"자동화 완료 | 총 딜레이 {self.total_delay_seconds:.2f}초")
        self.log_message("\n[자동화] 크롤링 및 AI 글작성 흐름이 종료되었습니다.")
        self.open_result_button.config(state="normal")
        messagebox.showinfo(
            "완료",
            "크롤링 후 AI 글작성(자동화)까지 완료되었습니다.\n로그에서 md 저장 경로를 확인하세요.",
        )
        self.reset_ui()

    def reset_ui(self):
        """UI를 초기 상태로 리셋"""
        self.is_crawling = False
        self.ai_busy = False
        self._progress_context = "idle"
        self.start_button.config(state="normal")
        self.automation_button.config(state="normal")
        self.ai_write_button.config(state="normal")
        self.stop_button.config(state="disabled")
        self.keyword_entry.config(state="normal")
        self.count_spinbox.config(state="normal")
        self.guidelines_text.config(state="normal")
        self.ai_provider_combo.config(state="readonly")
        self.openai_model_combo.config(state="readonly")
        self.gemini_model_combo.config(state="readonly")
        self.pick_folder_button.config(state="normal")
        self.clear_folder_button.config(state="normal")
        self.refresh_api_usage_display()
        self._sync_provider_dependent_widgets()
        self.status_var.set(f"준비 완료 | v{__version__}")
        self.progress_var.set(0)

    def open_result_folder(self):
        """결과 폴더 열기 (exe/스크립트 위치/result)"""
        result_dir = Path(get_result_dir(date_included=False))
        if result_dir.exists():
            try:
                # Windows에서 폴더 열기
                if os.name == 'nt':
                    os.startfile(str(result_dir))
                # macOS에서 폴더 열기
                elif os.name == 'posix':
                    if sys.platform == 'darwin':  # macOS
                        os.system(f'open "{result_dir}"')
                    else:  # Linux
                        os.system(f'xdg-open "{result_dir}"')
                else:
                    # 크로스 플랫폼 방식
                    webbrowser.open(str(result_dir))
            except Exception as e:
                messagebox.showerror("오류", f"결과 폴더를 열 수 없습니다: {e}")
        else:
            messagebox.showwarning("경고", "결과 폴더가 존재하지 않습니다.")


def main():
    """메인 함수"""
    load_project_dotenv()
    root = tk.Tk()
    app = BlogCrawlerGUI(root)

    # 창 닫기 이벤트 처리
    def on_closing():
        if app.ai_busy:
            messagebox.showinfo("안내", "AI 글작성이 진행 중입니다. 완료될 때까지 기다리거나 작업 관리자에서 종료해 주세요.")
            return
        if app.is_crawling:
            if messagebox.askyesno("확인", "크롤링이 진행 중입니다. 정말 종료하시겠습니까?"):
                app.stop_crawling()
                app._flush_guidelines_autosave()
                app._save_gui_preferences()
                root.destroy()
        else:
            app._flush_guidelines_autosave()
            app._save_gui_preferences()
            root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_closing)
    root.mainloop()


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        traceback.print_exc()
        err_msg = f"프로그램 시작 중 오류:\n\n{e}"
        try:
            root = tk.Tk()
            root.withdraw()
            messagebox.showerror("오류", err_msg)
        except Exception:
            print(err_msg, file=sys.stderr)
        sys.exit(1)
