@echo off
rem Runs INSIDE Windows Sandbox: the installed athc autocontinue, its lines and its log
rem to Desktop\out.
rem A test that needs its own settings puts an athc.toml in assets\config.
if exist "%~dp0config\athc.toml" set "ATHC_CONFIG_DIR=%~dp0config"
set "ATHC_LOG_DIR=C:\Users\WDAGUtilityAccount\Desktop\out"
"C:\Users\WDAGUtilityAccount\AppData\Local\Programs\Assistant to the Head Coach\athc.exe" autocontinue > C:\Users\WDAGUtilityAccount\Desktop\out\ac-out.txt 2> C:\Users\WDAGUtilityAccount\Desktop\out\ac-err.txt
