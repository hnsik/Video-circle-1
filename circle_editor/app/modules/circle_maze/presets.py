import json
from .models import validate

def encode(config):
    return dict(schema="video-circle-studio/circle-maze",version=1,data=validate(config))

def decode(document):
    if not isinstance(document,dict):raise ValueError("Некорректный JSON пресета.")
    # Explicit migration of the early unwrapped configuration format.
    if "schema" not in document and "rings" in document:
        return validate(document)
    if document.get("schema")!="video-circle-studio/circle-maze":raise ValueError("Это не пресет Circle Maze.")
    if document.get("version")!=1:raise ValueError("Версия пресета новее поддерживаемой.")
    return validate(document["data"])
