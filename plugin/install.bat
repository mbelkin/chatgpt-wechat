@echo off
net session >nul 2>&1 || (powershell -Command "Start-Process -FilePath '%~f0' -Verb RunAs" & exit /b)
"%~dp0server\wx-mcp.exe" --install
