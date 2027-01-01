@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Her 10 dakikada bir GERCEKTEN yanitlar. Durdurmak icin pencereyi kapatin.
pause
py bot.py --gonder --surekli 10
pause
