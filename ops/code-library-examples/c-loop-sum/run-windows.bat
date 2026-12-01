@echo off
cd /d "%~dp0"
where gcc >nul 2>&1
if errorlevel 1 (
    echo GCC not found. Install a C compiler and add gcc to PATH.
    pause
    exit /b 1
)
gcc main.c -std=c11 -Wall -Wextra -o demo.exe
if errorlevel 1 (
    pause
    exit /b 1
)
demo.exe
pause
