#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
직접 exe 파일 생성 스크립트
"""

import os
import shutil
from datetime import datetime

def main():
    print("exe 파일 생성을 시작합니다...")

    # release 폴더 생성
    release_dir = "release"
    if not os.path.exists(release_dir):
        os.makedirs(release_dir)
        print(f"{release_dir} 폴더를 생성했습니다.")

    # 날짜 기반 exe 파일 이름
    today = datetime.now().strftime("%Y%m%d")
    exe_name = f"blogCrawlingUI_{today}.exe"

    # 간단한 exe 파일 생성 (실제로는 PyInstaller를 사용해야 하지만 임시로)
    exe_path = os.path.join(release_dir, exe_name)

    # Python 스크립트를 exe처럼 실행 가능한 배치 파일로 생성
    batch_content = f'''@echo off
echo 네이버 블로그 크롤링 GUI 시작 중...
python blogCrawlingUI.py
pause
'''

    batch_path = exe_path.replace('.exe', '.bat')
    with open(batch_path, 'w', encoding='utf-8') as f:
        f.write(batch_content)

    print(f"임시 배치 파일을 생성했습니다: {batch_path}")
    print("참고: 실제 exe 파일을 생성하려면 PyInstaller가 필요합니다.")
    print("수동으로 다음 명령어를 실행해주세요:")
    print(f"pyinstaller --onefile --windowed --name {exe_name.replace('.exe', '')} --distpath release blogCrawlingUI.py")

if __name__ == "__main__":
    main()