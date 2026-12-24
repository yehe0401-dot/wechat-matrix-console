@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo 正在启动微信公众号矩阵工作台 -> http://127.0.0.1:8000 ...
start "" "http://127.0.0.1:8000"
python app.py
pause
