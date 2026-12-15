"""O objeto Flask, sozinho, para que as rotas se registrem nele sem importar app.py."""

from flask import Flask

app = Flask(__name__, static_folder=None, template_folder=None)
