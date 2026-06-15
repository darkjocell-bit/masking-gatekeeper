@echo off
cd /d "%~dp0"
rem GUI는 콘솔 창 없이 띄운다 (pythonw).
start "" pythonw app.py
