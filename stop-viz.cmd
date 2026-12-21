@echo off
cd /d "%~dp0"
wsl -d Ubuntu-22.04 -u root -- bash sdn-viz/wsl.sh stop
