@echo off
cd /d "%~dp0"
python -c "import numpy, matplotlib" 2>nul || python -m pip install -r requirements.txt
python main.py
if errorlevel 1 pause
