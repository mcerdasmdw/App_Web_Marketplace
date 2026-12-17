"""Punto de entrada local del Tablero analítico Olist.

Responsabilidad: importar create_app desde app, crear la aplicacion Flask y
ejecutarla en http://localhost:5000. Se ejecuta con el mismo Python del
proyecto (uv run). Nunca se usa pip.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import create_app

app = create_app()

if __name__ == "__main__":
    app.run(host="localhost", port=5000, debug=True)
