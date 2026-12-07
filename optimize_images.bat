@echo off
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (py -3 tools\optimize_images.py %*) else (python tools\optimize_images.py %*)
if errorlevel 1 echo Conversion failed. Please check the message above.
pause
