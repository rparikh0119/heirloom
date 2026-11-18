@echo off
REM Double-click to start Patinas brain for a playtest. Ctrl+C to stop, then press any key to start the next tester.
cd /d E:\HEIRLOOM\brain
call .venv\Scripts\activate.bat
:loop
set T=
set /p T=Tester name (no spaces, Enter = shared class_test): 
if "%T%"=="" set T=test
python scripts\run.py --body unity --voice --mic 2 --cartridge cartridges\class_%T% --learn
echo.
echo Stopped. Press any key for the next tester.
pause >nul
goto loop
