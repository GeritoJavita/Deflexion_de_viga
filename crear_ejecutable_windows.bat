@echo off
cd /d "%~dp0"
python -m pip install -r requirements.txt pyinstaller || goto error
python -m PyInstaller --noconfirm --onefile --windowed --name DeflexionVigas --add-data "recursos;recursos" main.py || goto error
echo.
echo Listo: el ejecutable esta en la carpeta dist\DeflexionVigas.exe
pause
exit /b
:error
echo.
echo Hubo un error. Revise que Python este instalado y que haya internet.
pause
