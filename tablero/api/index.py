"""Punto de entrada para Vercel del Tablero analítico Olist.

Responsabilidad: agregar la carpeta tablero a la ruta de Python, importar
create_app desde app y exponer la variable de nivel modulo app = create_app()
para que Vercel la sirva como aplicacion WSGI. No contiene logica de negocio.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app

app = create_app()
