@echo off
title Debate Arena - AI辩论直播间
echo ========================================
echo   Debate Arena - AI辩论直播间
echo ========================================
echo.

cd /d "%~dp0backend"

echo [1/2] 安装 Python 依赖...
pip install -r requirements.txt -q

echo [2/2] 启动服务...
echo.
echo 浏览器打开: http://localhost:8000
echo ========================================
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

pause
