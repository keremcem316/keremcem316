@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Yanitlar GERCEKTEN paylasilacak. Vazgecmek icin pencereyi kapatin.
pause
py bot.py --gonder
pause
