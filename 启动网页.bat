@echo off
title TACO 桌面垃圾检测 - 网页服务
cd /d "%~dp0"
set "ENV=%~dp0..\venvs\taco-yolo"
if not exist "%ENV%\Scripts\python.exe" (
  echo [错误] 找不到 Python 环境：%ENV%
  echo 请确认 深度学习\venvs\taco-yolo 这个文件夹还在。
  pause
  exit /b 1
)
echo ============================================================
echo  普洱学院理工学院机房桌面垃圾检测
echo  环境：%ENV%
echo  启动后请用浏览器打开：http://127.0.0.1:5000
echo  关闭服务：在本窗口按 Ctrl + C
echo ============================================================
echo.
"%ENV%\Scripts\python.exe" web_app.py
echo.
echo 服务已停止。
pause
