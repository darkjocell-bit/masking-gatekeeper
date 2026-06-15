@echo off
chcp 65001 >nul
cd /d "%~dp0"
rem 폴더형(onedir) 빌드 — 단일 exe보다 백신 오탐이 훨씬 적다. customtkinter 포함, 콘솔 창 없음.
python -m pip install --quiet customtkinter pyinstaller
pyinstaller --noconsole --onedir --collect-all customtkinter --name 마스킹게이트키퍼 app.py -y
echo.
echo 완료 ^> dist\마스킹게이트키퍼\  (이 폴더를 통째로 zip 해서 배포)
pause
