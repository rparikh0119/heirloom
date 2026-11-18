@echo off
REM ===========================================================================
REM  THURSDAY, BEAT 1: meet a droid that knows nothing about you.
REM  Wipes demo_live/ and rebuilds it from demo_masters/, so however many times
REM  you rehearsed, this one starts blank. Run this one FIRST.
REM ===========================================================================
cd /d E:\HEIRLOOM\brain
call .venv\Scripts\activate
python scripts\demo.py
if errorlevel 1 (
  echo.
  echo  A MASTER CARTRIDGE HAS BEEN WRITTEN TO. Do not demo until that is sorted.
  pause
  exit /b 1
)
echo.
echo  Blank droid. Ask it what it knows about you.
echo.
python scripts\run.py --body unity --voice --mic 2 --cartridge cartridges\demo_live\blank --learn --name FRESH
pause
