#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PyInstaller를 사용하여 blogCrawlingUI.py를 exe로 빌드하는 스크립트
"""

import os
import re
import sys
from datetime import datetime


def get_version_from_source():
    """blogCrawlingUI.py에서 __version__ 값을 추출"""
    script_dir = os.path.dirname(os.path.abspath(__file__))
    source_path = os.path.join(script_dir, "blogCrawlingUI.py")
    with open(source_path, "r", encoding="utf-8") as f:
        content = f.read()
    match = re.search(r'__version__\s*=\s*["\']([^"\']+)["\']', content)
    return match.group(1) if match else "0.0.0"


def main():
    """메인 함수"""
    print("네이버 블로그 크롤링 GUI exe 빌드 스크립트")
    print("=" * 50)

    # 작업 디렉토리 확인
    script_dir = os.path.dirname(os.path.abspath(__file__))
    os.chdir(script_dir)
    print(f"작업 디렉토리: {script_dir}")

    # 필수 패키지 확인 (blogcontentsClawring 의존성)
    required_pkgs = [
        ("requests", "requests"),
        ("bs4", "beautifulsoup4"),
        ("dotenv", "python-dotenv"),  # get_blog_posts_by_keyword() 에서 .env 로드
    ]
    for mod_name, pip_name in required_pkgs:
        try:
            __import__(mod_name)
            print(f"  {mod_name} 확인됨")
        except ImportError:
            print(f"{pip_name} 설치 중...")
            import subprocess
            subprocess.check_call([sys.executable, "-m", "pip", "install", pip_name])
            break

    # PyInstaller import 시도
    try:
        import PyInstaller.__main__
        print("PyInstaller가 이미 설치되어 있습니다.")
    except ImportError:
        print("PyInstaller를 설치합니다...")
        try:
            import subprocess
            subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller"])
            import PyInstaller.__main__
            print("PyInstaller 설치 완료!")
        except Exception as e:
            print(f"PyInstaller 설치 실패: {e}")
            return 1

    # 버전 및 날짜 기반 exe 이름 생성
    version = get_version_from_source()
    today = datetime.now().strftime("%Y%m%d")
    exe_name = f"blogCrawlingUI_v{version}_{today}"

    print(f"버전: {version}")
    print(f"exe 파일을 빌드합니다: {exe_name}.exe")

    release_dir = os.path.join(script_dir, "release")
    build_dir = os.path.join(script_dir, "build")
    os.makedirs(release_dir, exist_ok=True)
    os.makedirs(build_dir, exist_ok=True)

    # PyInstaller 인자 구성 (함수 내부 import·동적 import로 감지 못하는 모듈 명시적 포함)
    hidden_imports = [
        "requests",
        "bs4",
        "dotenv",  # get_blog_posts_by_keyword() 내부에서 from dotenv import load_dotenv
        "charset_normalizer",  # requests 의존성
        "idna",  # requests/urllib3 URL 처리
        "soupsieve",  # beautifulsoup4 CSS 셀렉터 (bs4 4.12+)
    ]
    args = [
        "--onefile",  # 단일 exe 파일 생성
        "--windowed",  # 콘솔 창 숨김 (GUI 앱용)
        "--name", exe_name,
        "--distpath", release_dir,
        "--workpath", build_dir,
        "--specpath", build_dir,
    ]
    for mod in hidden_imports:
        args.extend(["--hidden-import", mod])
    args.append("blogCrawlingUI.py")

    print("빌드 인자:", args)

    try:
        # PyInstaller 실행
        PyInstaller.__main__.run(args)

        # 생성된 exe 파일 경로 확인
        exe_path = os.path.join(release_dir, f"{exe_name}.exe")
        if os.path.exists(exe_path):
            file_size = os.path.getsize(exe_path) / (1024 * 1024)  # MB 단위
            print(f"파일 위치: {os.path.abspath(exe_path)} ({file_size:.2f} MB)")
            print("\nexe 파일 생성이 완료되었습니다!")
            print("블로그크롤링/release 폴더를 확인해주세요.")
            return 0
        else:
            print("exe 파일이 생성되지 않았습니다.")
            return 1

    except Exception as e:
        print(f"빌드 중 오류 발생: {e}")
        return 1

if __name__ == "__main__":
    sys.exit(main())