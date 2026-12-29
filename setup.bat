@echo off
cd /d "%~dp0"
python -m venv .venv || goto :fail
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt || goto :fail
choice /m "Install voice support (larger download)"
if errorlevel 2 goto :model
pip install -r requirements-voice.txt || goto :fail
:model
choice /m "Download the local model now (several GB, choose N for cloud-only use)"
if errorlevel 2 goto :done
python -m piko --download-model || goto :fail
:done
echo.
echo Setup finished. Double-click run.bat
pause
exit /b 0
:fail
echo.
echo Setup failed. Check that Python 3.10+ and Ollama are installed, then run setup.bat again.
pause
exit /b 1
