"""Fabrica de la aplicacion Flask del Tablero analítico Olist.

Responsabilidad: define create_app() que instancia Flask, registra el
blueprint de rutas de controllers/routes.py, configura las carpetas de
templates y estaticos, y devuelve la aplicacion. No contiene logica de negocio.
"""
from flask import Flask

from app.controllers import routes


def create_app():
    app = Flask(
        __name__,
        template_folder="views/templates",
        static_folder="static",
    )
    app.register_blueprint(routes.bp)
    return app
