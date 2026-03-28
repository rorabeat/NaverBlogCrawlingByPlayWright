#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
네이버 블로그 크롤링 GUI 애플리케이션

이 애플리케이션은 네이버 블로그 크롤링을 위한 GUI 인터페이스를 제공합니다.
"""

__version__ = "1.0.2"

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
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

# blogcontentsClawring.py에서 필요한 함수들 import
try:
    from blogcontentsClawring import (
        get_blog_posts_by_keyword,
        crawl_multiple_posts,
        get_result_dir,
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
        self.root.geometry("760x680")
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
        keyword_frame.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 15))

        ttk.Label(keyword_frame, text="키워드(콤마로 구분):").grid(row=0, column=0, sticky=tk.W, pady=5)
        self.keyword_var = tk.StringVar()
        self.keyword_entry = ttk.Entry(keyword_frame, textvariable=self.keyword_var, width=40)
        self.keyword_entry.grid(row=0, column=1, sticky=(tk.W, tk.E), padx=(10, 0), pady=5)

        ttk.Label(keyword_frame, text="크롤링할 갯수:").grid(row=1, column=0, sticky=tk.W, pady=5)
        self.count_var = tk.IntVar(value=5)
        self.count_spinbox = tk.Spinbox(keyword_frame, from_=1, to=50, textvariable=self.count_var, width=10)
        self.count_spinbox.grid(row=1, column=1, sticky=tk.W, padx=(10, 0), pady=5)

        # 버튼 프레임
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=2, column=0, columnspan=2, pady=(10, 20))

        self.start_button = ttk.Button(button_frame, text="크롤링 시작",
                                     command=self.start_crawling, style="Accent.TButton")
        self.start_button.grid(row=0, column=0, padx=(0, 10))

        self.stop_button = ttk.Button(button_frame, text="중지", command=self.stop_crawling, state="disabled")
        self.stop_button.grid(row=0, column=1, padx=(0, 10))

        self.open_result_button = ttk.Button(button_frame, text="결과 폴더 열기",
                                          command=self.open_result_folder, state="disabled")
        self.open_result_button.grid(row=0, column=2)

        # 진행 상황 표시 영역
        progress_frame = ttk.LabelFrame(main_frame, text="진행 상황", padding="10")
        progress_frame.grid(row=3, column=0, columnspan=2, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 10))

        # 진행바
        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(progress_frame, variable=self.progress_var, maximum=100)
        self.progress_bar.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 10))

        # 로그 텍스트 영역
        self.log_text = tk.Text(progress_frame, height=24, wrap=tk.WORD, state="disabled")
        scrollbar = ttk.Scrollbar(progress_frame, orient=tk.VERTICAL, command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=scrollbar.set)

        self.log_text.grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        scrollbar.grid(row=1, column=1, sticky=(tk.N, tk.S))

        # 상태 표시줄
        self.status_var = tk.StringVar()
        self.status_var.set(f"준비 완료 | v{__version__}")
        status_bar = ttk.Label(main_frame, textvariable=self.status_var, relief=tk.SUNKEN, anchor=tk.W)
        status_bar.grid(row=4, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 0))

        # 그리드 설정
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        main_frame.rowconfigure(3, weight=1)
        keyword_frame.columnconfigure(1, weight=1)
        progress_frame.columnconfigure(0, weight=1)
        progress_frame.rowconfigure(1, weight=1)

        # 스타일 설정
        style = ttk.Style()
        style.configure("Accent.TButton", font=("Arial", 10, "bold"))

        # 단축키 설정
        self.root.bind('<Return>', lambda e: self.start_crawling())
        self.root.bind('<Escape>', lambda e: self.stop_crawling())

        # 크롤링 상태
        self.is_crawling = False
        self.crawl_thread = None
        self.total_posts = 0
        self.completed_posts = 0
        self.current_post_index = 0
        self.total_delay_seconds = 0.0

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

    def update_progress_display(self):
        """진행률/딜레이 정보를 프로그래스바와 상태바에 반영"""
        if threading.current_thread() is not threading.main_thread():
            self.root.after(0, self.update_progress_display)
            return

        if self.total_posts > 0:
            percent = (self.completed_posts / self.total_posts) * 100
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

    def start_crawling(self):
        """크롤링 시작"""
        raw_keywords = self.keyword_var.get().strip()
        count = self.count_var.get()
        keywords = self.parse_keywords(raw_keywords)

        if not keywords:
            messagebox.showwarning("입력 오류", "키워드를 입력해주세요.\n예: 키워드1, 키워드2")
            self.keyword_entry.focus()
            return

        if not (1 <= count <= 50):
            messagebox.showwarning("입력 오류", "크롤링 갯수는 1-50 사이로 입력해주세요.")
            return

        # 크롤링 시작 확인
        keyword_preview = ", ".join(keywords)
        if len(keyword_preview) > 70:
            keyword_preview = f"{keyword_preview[:67]}..."
        if not messagebox.askyesno("확인", f"키워드 {len(keywords)}개({keyword_preview})로\n각 키워드당 {count}개의 블로그를 크롤링하시겠습니까?"):
            return

        # UI 상태 변경
        self.is_crawling = True
        self.start_button.config(state="disabled")
        self.stop_button.config(state="normal")
        self.open_result_button.config(state="disabled")
        self.keyword_entry.config(state="disabled")
        self.count_spinbox.config(state="disabled")

        self.status_var.set("크롤링 준비 중...")
        self.progress_var.set(0)
        self.clear_log()
        self.total_posts = 0
        self.completed_posts = 0
        self.current_post_index = 0
        self.total_delay_seconds = 0.0

        # 크롤링 스레드 시작
        self.crawl_thread = threading.Thread(target=self.run_crawling, args=(keywords, count))
        self.crawl_thread.daemon = True
        self.crawl_thread.start()

    def stop_crawling(self):
        """크롤링 중지"""
        if self.is_crawling:
            self.is_crawling = False
            self.status_var.set("크롤링 중지 중...")
            self.log_message("사용자에 의해 크롤링이 중지되었습니다.")

    def run_crawling(self, keywords, count):
        """크롤링 실행 (별도 스레드에서 실행)"""
        try:
            # 블로그 검색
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

                # 크롤링 실행
                with redirect_stdout(gui_stream), redirect_stderr(gui_stream):
                    crawl_multiple_posts(post_urls, keyword)

            if (not any_success) and self.is_crawling:
                self.root.after(0, lambda: messagebox.showwarning("검색 결과", "입력한 키워드들로 검색된 블로그가 없습니다."))
                self.root.after(0, self.reset_ui)
                return

            if self.is_crawling:  # 중지되지 않은 경우
                self.root.after(0, self.crawling_completed)

        except Exception as e:
            error_msg = f"크롤링 중 오류 발생: {str(e)}"
            self.log_message(error_msg)
            self.root.after(0, lambda: messagebox.showerror("오류", error_msg))
            self.root.after(0, self.reset_ui)

    def crawling_completed(self):
        """크롤링 완료 처리"""
        self.completed_posts = max(self.completed_posts, self.total_posts)
        self.progress_var.set(100)
        self.status_var.set(f"크롤링 완료 | 총 딜레이 {self.total_delay_seconds:.2f}초")
        self.progress_var.set(100)
        self.log_message("\n크롤링이 완료되었습니다!")
        self.log_message(f"총 누적 딜레이: {self.total_delay_seconds:.2f}초")
        self.log_message("결과 폴더를 확인해주세요.")

        # 결과 폴더 열기 버튼 활성화
        self.open_result_button.config(state="normal")

        # 성공 메시지 표시
        messagebox.showinfo("완료", "블로그 크롤링이 완료되었습니다!\n\n결과 폴더 열기 버튼을 클릭하여 결과를 확인하세요.")

        self.reset_ui()

    def reset_ui(self):
        """UI를 초기 상태로 리셋"""
        self.is_crawling = False
        self.start_button.config(state="normal")
        self.stop_button.config(state="disabled")
        self.keyword_entry.config(state="normal")
        self.count_spinbox.config(state="normal")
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
    root = tk.Tk()
    app = BlogCrawlerGUI(root)

    # 창 닫기 이벤트 처리
    def on_closing():
        if app.is_crawling:
            if messagebox.askyesno("확인", "크롤링이 진행 중입니다. 정말 종료하시겠습니까?"):
                app.stop_crawling()
                root.destroy()
        else:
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
