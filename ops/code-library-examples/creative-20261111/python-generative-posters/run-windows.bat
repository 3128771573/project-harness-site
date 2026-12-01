@echo off
cd /d "%~dp0"
where py >nul 2>&1
if errorlevel 1 (python poster.py) else (py -3 poster.py)
if errorlevel 1 (echo See error above. Install Python or choose another output filename. & pause & exit /b 1)
start "" "poster.svg"
pause
