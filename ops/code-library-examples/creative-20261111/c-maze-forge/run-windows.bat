@echo off
cd /d "%~dp0"
where gcc >nul 2>&1
if errorlevel 1 (echo GCC not found. Install GCC and add it to PATH. & pause & exit /b 1)
gcc main.c -std=c11 -Wall -Wextra -O2 -o maze.exe
if errorlevel 1 (pause & exit /b 1)
maze.exe
if errorlevel 1 (pause & exit /b 1)
start "" "maze.svg"
pause
