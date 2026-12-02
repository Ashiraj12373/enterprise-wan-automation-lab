@echo off
setlocal
python -m wanlab --config configs\topology.json validate
if errorlevel 1 exit /b 1
python -m wanlab --config configs\topology.json generate --out build\configs
if errorlevel 1 exit /b 1
python -m wanlab --config configs\topology.json audit --dir build\configs
if errorlevel 1 exit /b 1
python -m pytest -q
if errorlevel 1 exit /b 1
echo All network design, config audit, and test checks passed.
