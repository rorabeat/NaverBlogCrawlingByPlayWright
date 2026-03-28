#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
실제 exe 파일을 생성하는 스크립트
"""

import os
import sys
import subprocess
from datetime import datetime

def main():
    print("실제 exe 파일 생성을 시작합니다...")
    print("=" * 50)

    # 작업 디렉토리 변경
    script_dir = os.path.dirname(os.path.abspath(__file__))
    os.chdir(script_dir)
    print(f"작업 디렉토리: {script_dir}")

    # release 폴더 생성
    release_dir = "release"
    if not os.path.exists(release_dir):
        os.makedirs(release_dir)
        print(f"{release_dir} 폴더를 생성했습니다.")

    # 기존 플레이스홀더 파일 삭제
    placeholder_exe = os.path.join(release_dir, "blogCrawlingUI_20250123.exe")
    if os.path.exists(placeholder_exe):
        os.remove(placeholder_exe)
        print("기존 플레이스홀더 파일을 삭제했습니다.")

    # PyInstaller 설치 확인 및 설치
    try:
        import PyInstaller
        print("PyInstaller가 이미 설치되어 있습니다.")
    except ImportError:
        print("PyInstaller를 설치합니다...")
        try:
            subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller"])
            import PyInstaller
            print("PyInstaller 설치 완료!")
        except subprocess.CalledProcessError as e:
            print(f"PyInstaller 설치 실패: {e}")
            print("수동으로 설치해주세요: pip install pyinstaller")
            return 1

    # 날짜 기반 exe 이름
    today = datetime.now().strftime("%Y%m%d")
    exe_name = f"blogCrawlingUI_{today}"

    print(f"exe 파일을 빌드합니다: {exe_name}.exe")

    # PyInstaller 실행
    try:
        import PyInstaller.__main__

        args = [
            "--onefile",  # 단일 exe 파일
            "--windowed",  # 콘솔 창 숨김
            "--name", exe_name,
            "--distpath", release_dir,
            "--workpath", "build",
            "--specpath", "build",
            "--clean",  # 이전 빌드 파일 정리
            "blogCrawlingUI.py"
        ]

        print("PyInstaller 실행 중...")
        PyInstaller.__main__.run(args)

        # 결과 확인
        exe_path = os.path.join(release_dir, f"{exe_name}.exe")
        if os.path.exists(exe_path):
            file_size = os.path.getsize(exe_path) / (1024 * 1024)  # MB
            print("
✅ exe 파일 생성 성공!"            print(".2f"            print(f"📁 위치: {os.path.abspath(exe_path)}")
            print("\n🎉 exe 파일이 성공적으로 생성되었습니다!")
            print("이제 더블클릭하여 실행할 수 있습니다.")
            return 0
        else:
            print("❌ exe 파일이 생성되지 않았습니다.")
            return 1

    except Exception as e:
        print(f"❌ 빌드 중 오류 발생: {e}")
        print("\n문제 해결 방법:")
        print("1. 모든 Python 패키지가 설치되어 있는지 확인: pip install -r ../requirements.txt")
        print("2. PyInstaller 재설치: pip install --upgrade pyinstaller")
        print("3. Python 버전 확인 (3.8 이상 권장)")
        return 1

if __name__ == "__main__":
    sys.exit(main())