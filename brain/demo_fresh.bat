@echo off
REM ===========================================================================
REM  THURSDAY, BEAT 3: same body, a blank cartridge. It does not know them.
REM  No reset, so beat 2's cartridge keeps what it was taught and you can
REM  go back to it if someone asks.
REM ===========================================================================
cd /d E:\HEIRLOOM\brain
call .venv\Scripts\activate
echo.
echo  Blank cartridge in the same droid. Ask it the same question.
echo.
python scripts\run.py --body unity --voice --mic 2 --cartridge cartridges\demo_live\second --learn --name BLANK
pause
