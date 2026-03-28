#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
크롤링된 UTF-8 txt(상단 메타 + 제목·본문)를 읽어 AI로 블로그 완성 글을 마크다운(.md)으로 저장한다.

환경변수: 프로젝트(스크립트·exe와 같은 폴더)의 .env 에 두면 load_project_dotenv()로 자동 로드된다.
- BLOG_AI_PROVIDER: "openai" | "gemini" | "auto" (기본 auto — OPENAI_API_KEY가 있으면 OpenAI, 없으면 GEMINI_API_KEY)
- OPENAI_API_KEY, GEMINI_API_KEY: API 키(하드코딩 금지)
- OPENAI_MODEL: GUI 미선택 시 기본 gpt-5.4-mini (GUI 모델 콤보가 우선)
- GEMINI_MODEL: GUI 미선택 시 기본 gemini-2.0-flash
- 글작성 API 성공 시 `api_usage_stats.json`에 호출 횟수 누적(오늘/전체)

마크다운 제목 규칙(모델 출력 강제):
- 문서 맨 앞 최상위 제목은 정확히 한 줄의 `# 제목`만 사용한다.
- 소제목은 `##`, 필요 시 `###`까지 계층을 명확히 한다.
- `#`/`##` 앞뒤로 빈 줄을 두어 렌더러에서 제목이 눈에 띄게 구분되게 한다.

GUI 연동(참고):
- 「크롤링 시작」: 크롤만 수행.
- 「글작성하기」: 폴더 내 모든 .txt 원문을 한 번에 API에 넘겨 완성 글 1편을 소스 폴더에 `<폴더명>_completed_YYYYMMDD_HHMMSS.md`로 저장(타임스탬프로 중복 방지).
- 「자동화」: 크롤로 저장된 txt를 키워드(부모) 폴더별로 묶어, 폴더당 통합 글 1편씩 작성.

지침(프롬프트) 텍스트 파일 경로는 GUI에서 `ai_guidelines.txt`(스크립트 폴더)로 관리한다.
"""

from __future__ import annotations

import json
import os
import re
import threading
from collections import OrderedDict
from datetime import date, datetime
from pathlib import Path
from typing import Callable, List, Optional, Tuple

# OpenAI 글작성에 허용하는 모델만(콤보·검증 공통; API 키·플랜에 따라 실제 호출은 제한될 수 있음)
OPENAI_MODEL_CHOICES: Tuple[str, ...] = (
    "gpt-5.4-mini",
    "gpt-5.4",
    "gpt-5.4-nano",
)
GEMINI_MODEL_CHOICES: Tuple[str, ...] = (
    "gemini-2.0-flash",
    "gemini-1.5-flash",
    "gemini-1.5-flash-8b",
    "gemini-1.5-pro",
)

API_USAGE_STATS_PATH = Path(__file__).resolve().parent / "api_usage_stats.json"
_usage_stats_lock = threading.Lock()

# 상대 import 없이 blogcontentsClawring의 결과 경로 규칙과 맞춘다
def _result_base_path() -> Path:
    from blogcontentsClawring import get_result_dir

    return Path(get_result_dir(date_included=False))


def default_crawl_txt_folder() -> Optional[Path]:
    """
    result/YYYYMMDD/<YYYYMMDD_키워드> 중, 그 안의 .txt 중 가장 최근 수정 시각이 가장 늦은 폴더를 반환.
    없으면 None.
    """
    result_base = _result_base_path()
    if not result_base.is_dir():
        return None

    date_dirs = sorted(
        [p for p in result_base.iterdir() if p.is_dir() and re.fullmatch(r"\d{8}", p.name)],
        key=lambda p: p.name,
        reverse=True,
    )
    best_folder: Optional[Path] = None
    best_mtime = 0.0
    for d in date_dirs:
        for sub in d.iterdir():
            if not sub.is_dir():
                continue
            for f in sub.glob("*.txt"):
                try:
                    m = f.stat().st_mtime
                except OSError:
                    continue
                if m >= best_mtime:
                    best_mtime = m
                    best_folder = sub
    return best_folder


def list_txt_files_in_folder(folder: Path) -> List[Path]:
    """폴더 바로 아래의 .txt만(하위 폴더 제외), 이름순."""
    if not folder.is_dir():
        return []
    return sorted(folder.glob("*.txt"), key=lambda p: p.name.lower())


def resolve_source_folder(custom_folder: Optional[str]) -> Optional[Path]:
    """custom_folder가 유효하면 그 경로, 아니면 default_crawl_txt_folder()."""
    if custom_folder:
        p = Path(custom_folder)
        if p.is_dir():
            return p.resolve()
    return default_crawl_txt_folder()


def _strip_markdown_fences(text: str) -> str:
    t = text.strip()
    if not t.startswith("```"):
        return t
    lines = t.split("\n")
    if lines and lines[0].startswith("```"):
        lines = lines[1:]
    if lines and lines[-1].strip() == "```":
        lines = lines[:-1]
    return "\n".join(lines).strip()


def _system_prompt() -> str:
    return (
        "당신은 한국어 블로그 글 편집자입니다. 사용자가 제공한 크롤링 원문(메타·제목·본문)을 바탕으로 "
        "새로운 완성 블로그 글을 마크다운으로만 출력합니다.\n\n"
        "마크다운 구조(반드시 준수):\n"
        "- 문서 맨 앞에 최상위 제목(H1)은 `# 제목` 형식의 줄을 딱 한 번만 씁니다(단일 `#` + 공백으로 시작하는 줄은 이 한 줄뿐).\n"
        "- 그 아래 소제목은 반드시 `##`, 필요하면 `###`만 사용합니다(`##`는 H1이 아닙니다).\n"
        "- 각 `#`/`##`/`###` 줄 앞에는 빈 줄을 두고, 단락 사이에도 빈 줄로 가독성을 확보합니다.\n"
        "- HTML 태그, 코드펜스(```)로 전체를 감싸지 마세요. 순수 마크다운 텍스트만 반환합니다.\n"
        "- 원문을 표절하지 말고 재구성·요약·보완하여 자연스러운 글을 씁니다."
    )


def _user_prompt(raw_txt: str, guidelines: str) -> str:
    parts = [
        "아래는 크롤링된 원문입니다. 이를 참고해 완성 블로그 글을 마크다운으로 작성하세요.\n\n",
        "--- 원문 시작 ---\n",
        raw_txt.strip(),
        "\n--- 원문 끝 ---\n",
    ]
    if guidelines.strip():
        parts.append("\n추가 지침(사용자):\n")
        parts.append(guidelines.strip())
        parts.append("\n")
    return "".join(parts)


def _today_usage_key() -> str:
    return date.today().strftime("%Y%m%d")


def get_blog_api_usage_stats() -> dict:
    """딕셔너리: total_calls, today_calls, day_key(YYYYMMDD)."""
    day_key = _today_usage_key()
    with _usage_stats_lock:
        if not API_USAGE_STATS_PATH.is_file():
            return {"total_calls": 0, "today_calls": 0, "day_key": day_key}
        try:
            data = json.loads(API_USAGE_STATS_PATH.read_text(encoding="utf-8"))
        except Exception:
            return {"total_calls": 0, "today_calls": 0, "day_key": day_key}
        total = int(data.get("total_calls", 0))
        by_day = data.get("by_day") or {}
        if not isinstance(by_day, dict):
            by_day = {}
        today_calls = int(by_day.get(day_key, 0))
        return {"total_calls": total, "today_calls": today_calls, "day_key": day_key}


def _record_blog_api_completion_unlocked() -> None:
    day_key = _today_usage_key()
    total = 0
    by_day: dict = {}
    if API_USAGE_STATS_PATH.is_file():
        try:
            data = json.loads(API_USAGE_STATS_PATH.read_text(encoding="utf-8"))
            total = int(data.get("total_calls", 0))
            raw_bd = data.get("by_day") or {}
            if isinstance(raw_bd, dict):
                by_day = {str(k): int(v) for k, v in raw_bd.items()}
        except Exception:
            pass
    total += 1
    by_day[day_key] = int(by_day.get(day_key, 0)) + 1
    API_USAGE_STATS_PATH.write_text(
        json.dumps({"total_calls": total, "by_day": by_day}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def record_blog_api_completion() -> None:
    """블로그 글 AI 호출이 정상 완료된 뒤 1회 호출."""
    with _usage_stats_lock:
        _record_blog_api_completion_unlocked()


def _resolve_provider(explicit: Optional[str]) -> str:
    raw = (explicit or os.getenv("BLOG_AI_PROVIDER", "auto") or "auto").strip().lower()
    if raw not in ("auto", "openai", "gemini"):
        raw = "auto"
    if raw == "auto":
        if os.getenv("OPENAI_API_KEY", "").strip():
            return "openai"
        if os.getenv("GEMINI_API_KEY", "").strip():
            return "gemini"
        raise RuntimeError(
            "BLOG_AI_PROVIDER=auto인데 OPENAI_API_KEY와 GEMINI_API_KEY가 모두 비어 있습니다."
        )
    if raw == "openai" and not os.getenv("OPENAI_API_KEY", "").strip():
        raise RuntimeError("OPENAI_API_KEY가 설정되어 있지 않습니다.")
    if raw == "gemini" and not os.getenv("GEMINI_API_KEY", "").strip():
        raise RuntimeError("GEMINI_API_KEY가 설정되어 있지 않습니다.")
    return raw


def _emit_detail_log(
    detail_log: Optional[Callable[[str], None]],
    *blocks: str,
) -> None:
    if not detail_log:
        return
    for b in blocks:
        detail_log(b)


def generate_blog_markdown(
    raw_txt: str,
    user_guidelines: str = "",
    provider: Optional[str] = None,
    *,
    openai_model: Optional[str] = None,
    gemini_model: Optional[str] = None,
    detail_log: Optional[Callable[[str], None]] = None,
) -> str:
    """원문 txt 전체 문자열을 받아 완성 마크다운 문자열을 반환."""
    from blogcontentsClawring import load_project_dotenv

    load_project_dotenv()
    prov = _resolve_provider(provider)
    system = _system_prompt()
    user = _user_prompt(raw_txt, user_guidelines)

    if prov == "openai":
        from openai import OpenAI

        model = (
            (openai_model or "").strip()
            or os.getenv("OPENAI_MODEL", "").strip()
            or "gpt-5.4-mini"
        )
        if model not in OPENAI_MODEL_CHOICES:
            prev = model
            model = "gpt-5.4-mini"
            _emit_detail_log(
                detail_log,
                f"[안내] OpenAI는 {', '.join(OPENAI_MODEL_CHOICES)} 만 지원합니다. "
                f"'{prev}' → '{model}' 로 바꿉니다.",
            )
        _emit_detail_log(
            detail_log,
            "========== [API 글쓰기 요청] OpenAI ==========",
            f"모델: {model}",
            "엔드포인트: chat.completions",
            f"temperature: 0.7",
            f"--- system 메시지 ({len(system)}자) ---",
            system,
            f"--- user 메시지 ({len(user)}자) ---",
            user,
            "========== [요청 본문 끝] ==========",
        )
        client = OpenAI()
        resp = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            temperature=0.7,
        )
        text = (resp.choices[0].message.content or "").strip()
        finish = getattr(resp.choices[0], "finish_reason", None)
        _emit_detail_log(
            detail_log,
            "========== [API 응답] OpenAI ==========",
            f"finish_reason: {finish}",
            f"--- assistant 본문 ({len(text)}자) ---",
            text if text else "(빈 문자열)",
            "========== [응답 끝] ==========",
        )
    else:
        import google.generativeai as genai

        model_name = (
            (gemini_model or "").strip()
            or os.getenv("GEMINI_MODEL", "").strip()
            or "gemini-2.0-flash"
        )
        _emit_detail_log(
            detail_log,
            "========== [API 글쓰기 요청] Google Gemini ==========",
            f"모델: {model_name}",
            "방식: generate_content (system_instruction + user 텍스트)",
            f"--- system_instruction ({len(system)}자) ---",
            system,
            f"--- user 입력 ({len(user)}자) ---",
            user,
            "========== [요청 본문 끝] ==========",
        )
        genai.configure(api_key=os.environ["GEMINI_API_KEY"])
        mdl = genai.GenerativeModel(
            model_name=model_name,
            system_instruction=system,
        )
        resp = mdl.generate_content(user)
        try:
            text = (resp.text or "").strip()
        except Exception as ex:
            raise RuntimeError(f"Gemini 응답을 텍스트로 읽을 수 없습니다: {ex}") from ex
        _emit_detail_log(
            detail_log,
            "========== [API 응답] Gemini ==========",
            f"--- 모델 출력 텍스트 ({len(text)}자) ---",
            text if text else "(빈 문자열)",
            "========== [응답 끝] ==========",
        )

    record_blog_api_completion()
    return _strip_markdown_fences(text)


def save_completed_markdown(
    source_txt_path: str,
    markdown_body: str,
) -> str:
    """
    원본 txt와 같은 부모 폴더에 `<stem>_completed_YYYYMMDD_HHMMSS.md`로 저장.
    """
    src = Path(source_txt_path)
    out_dir = src.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path = out_dir / f"{src.stem}_completed_{ts}.md"
    out_path.write_text(markdown_body, encoding="utf-8")
    return str(out_path.resolve())


def _sanitize_folder_filename(name: str, max_len: int = 100) -> str:
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(" .")
    if len(s) > max_len:
        s = s[:max_len].rstrip(" .")
    return s or "blog"


def save_combined_folder_markdown(
    folder: Path,
    markdown_body: str,
) -> str:
    """같은 주제(키워드) 폴더에 여러 txt를 통합한 완성 글을 타임스탬프 파일명으로 한 개 저장."""
    out_dir = folder.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = _sanitize_folder_filename(folder.name)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path = out_dir / f"{stem}_completed_{ts}.md"
    out_path.write_text(markdown_body, encoding="utf-8")
    return str(out_path.resolve())


def count_distinct_txt_parent_folders(txt_paths: List[str]) -> int:
    """세션 txt 경로들이 속한 서로 다른 부모(키워드) 폴더 개수."""
    if not txt_paths:
        return 0
    return len({str(Path(p).resolve().parent) for p in txt_paths})


def _combined_raw_from_txts(txt_paths: List[Path]) -> str:
    blocks: List[str] = []
    n = len(txt_paths)
    for i, path in enumerate(txt_paths, 1):
        raw = path.read_text(encoding="utf-8")
        blocks.append(f"=== 원문 {i}/{n} (파일: {path.name}) ===\n{raw.strip()}")
    header = (
        "[안내] 아래는 동일 주제 폴더에서 크롤링한 여러 게시물의 원문입니다. "
        "이들을 종합·재구성하여 하나의 자연스러운 완성 블로그 글(단일 흐름, 불필요한 반복 제거)로 작성하세요.\n\n"
    )
    return header + "\n\n".join(blocks)


def process_folder_combined(
    folder: Path,
    txt_paths: List[str],
    user_guidelines: str,
    log: Optional[Callable[[str], None]] = None,
    provider: Optional[str] = None,
    *,
    openai_model: Optional[str] = None,
    gemini_model: Optional[str] = None,
    detail_log: Optional[Callable[[str], None]] = None,
    progress: Optional[Callable[[float, str], None]] = None,
) -> Optional[str]:
    """
    폴더 내 txt 전체를 한 번에 API에 넘겨 완성 md 1개 저장. 성공 시 저장 경로, 실패 시 None.
    """
    paths = [Path(p) for p in txt_paths]
    paths = [p for p in paths if p.is_file()]
    if not paths:
        if log:
            log("[AI 글작성] 처리할 txt가 없습니다.")
        return None
    paths.sort(key=lambda p: p.name.lower())

    def _p(pct: float, msg: str) -> None:
        if progress:
            progress(pct, msg)

    try:
        _p(5.0, "원문 txt 준비")
        if log:
            log(
                f"[AI 글작성] 소스 {len(paths)}개 txt를 통합하여 1편 생성 중… ({folder.name})"
            )
        combined = _combined_raw_from_txts(paths)
        _p(22.0, f"{len(paths)}개 원문 병합 완료")
        _p(35.0, "API로 블로그 글 생성 요청 중…")
        md = generate_blog_markdown(
            combined,
            user_guidelines,
            provider=provider,
            openai_model=openai_model,
            gemini_model=gemini_model,
            detail_log=detail_log,
        )
        _p(88.0, "마크다운 저장 중…")
        saved = save_combined_folder_markdown(folder, md)
        _p(100.0, "저장 완료")
        if log:
            log(f"[AI 글작성] 저장 완료: {saved}")
        return saved
    except Exception as e:
        if log:
            log(f"[AI 글작성] 실패: {e}")
        return None


def process_txt_paths(
    txt_paths: List[str],
    user_guidelines: str,
    log: Optional[Callable[[str], None]] = None,
    provider: Optional[str] = None,
    *,
    openai_model: Optional[str] = None,
    gemini_model: Optional[str] = None,
    detail_log: Optional[Callable[[str], None]] = None,
) -> List[str]:
    """
    각 txt를 읽어 AI 완성 후 md 저장. 성공한 md 경로 목록 반환.
    log가 있으면 한 줄씩 호출.
    (CLI·구버전 호환용 — GUI는 process_folder_combined 사용)
    """
    out: List[str] = []
    for i, p in enumerate(txt_paths, 1):
        path = Path(p)
        try:
            raw = path.read_text(encoding="utf-8")
        except Exception as e:
            if log:
                log(f"[AI 글작성] ({i}/{len(txt_paths)}) 읽기 실패 {path}: {e}")
            continue
        try:
            if log:
                log(f"[AI 글작성] ({i}/{len(txt_paths)}) 생성 중: {path.name}")
            md = generate_blog_markdown(
                raw,
                user_guidelines,
                provider=provider,
                openai_model=openai_model,
                gemini_model=gemini_model,
                detail_log=detail_log,
            )
            saved = save_completed_markdown(str(path), md)
            out.append(saved)
            if log:
                log(f"[AI 글작성] ({i}/{len(txt_paths)}) 저장 완료: {saved}")
        except Exception as e:
            if log:
                log(f"[AI 글작성] ({i}/{len(txt_paths)}) 실패 {path.name}: {e}")
    return out


def process_session_txt_paths_combined(
    session_txt_paths: List[str],
    user_guidelines: str,
    log: Optional[Callable[[str], None]] = None,
    provider: Optional[str] = None,
    *,
    openai_model: Optional[str] = None,
    gemini_model: Optional[str] = None,
    detail_log: Optional[Callable[[str], None]] = None,
    folder_progress: Optional[Callable[[int, int, str], None]] = None,
    progress_factory: Optional[
        Callable[[int, int], Optional[Callable[[float, str], None]]]
    ] = None,
) -> List[str]:
    """
    크롤 세션에서 모은 txt 경로를 부모 폴더별로 묶어, 폴더당 통합 글 1개씩 생성.
    반환: 저장된 md 경로 목록.

    folder_progress(done_idx, total_folders, folder_name): 각 폴더 처리 직후(done_idx 1..total).
    progress_factory(folder_index_1based, total_folders) -> process_folder_combined용 progress 콜백.
    """
    by_parent: OrderedDict[str, List[str]] = OrderedDict()
    for p in session_txt_paths:
        parent = str(Path(p).resolve().parent)
        by_parent.setdefault(parent, []).append(p)

    items = list(by_parent.items())
    total = len(items)
    saved: List[str] = []

    for folder_i, (parent, paths) in enumerate(items, start=1):
        folder = Path(parent)
        prog_cb = (
            progress_factory(folder_i, total) if progress_factory else None
        )
        out = process_folder_combined(
            folder,
            paths,
            user_guidelines,
            log=log,
            provider=provider,
            openai_model=openai_model,
            gemini_model=gemini_model,
            detail_log=detail_log,
            progress=prog_cb,
        )
        if folder_progress:
            folder_progress(folder_i, total, folder.name)
        if out:
            saved.append(out)
    return saved
