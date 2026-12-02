@echo off
title TACO 训练环境（已激活 venv）
cd /d "%~dp0"
set "ENV=%~dp0..\venvs\taco-yolo"
if not exist "%ENV%\Scripts\activate.bat" (
  echo [错误] 找不到 Python 环境：%ENV%
  pause
  exit /b 1
)
call "%ENV%\Scripts\activate.bat"
echo ============================================================
echo  已进入 taco-yolo 环境，当前目录就是项目目录
echo  python  -> %ENV%\Scripts\python.exe
echo  可用命令示例：
echo    yolo detect train model=yolo11n.pt data=datasets/data.yaml epochs=100 imgsz=416 batch=32 device=0 amp=True
echo    python -c "import torch; print(torch.__version__, torch.cuda.is_available())"
echo ============================================================
cmd /k
