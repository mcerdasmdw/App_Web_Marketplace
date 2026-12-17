@echo off
cd /d %~dp0
start "Tablero Olist" uv run tablero/iniciar_local.py
start "" http://localhost:5000
