@echo off
REM ===========================================================================
REM  THURSDAY, BEAT 2: same cartridge, restarted. It still knows them.
REM  No reset. This is the transfer: the body rebooted, the self is in the file.
REM ===========================================================================
cd /d E:\HEIRLOOM\brain
call .venv\Scripts\activate
echo.
python scripts\demo.py --check
echo.
echo  Same cartridge, new run. Ask it what it knows about you again.
echo.
python scripts\run.py --body unity --voice --mic 2 --cartridge cartridges\demo_live\blank --learn --name SAME SELF
pause
