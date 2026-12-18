@echo off
rem Double clic : récupère les sauvegardes du site sur le disque du BNC.
chcp 65001 >nul
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0recuperer_sauvegardes.ps1"
echo.
pause
