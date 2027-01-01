@echo off
chcp 65001 >nul
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  echo Python bulunamadi. Acilan sayfadan kurun, sonra bu dosyayi yeniden acin.
  start https://www.python.org/downloads/
  pause
  exit /b 1
)
echo DENEME: hicbir sey paylasilmaz.
py bot.py
pause
