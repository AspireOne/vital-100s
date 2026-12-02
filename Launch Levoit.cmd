@echo off
uv run --directory "%~dp0." --locked pythonw -m levoit_desktop
if errorlevel 1 pause
