@echo off
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (py -3 prepare_publish.py) else (python prepare_publish.py)
if errorlevel 1 echo Preparation failed. Do not upload.
pause
