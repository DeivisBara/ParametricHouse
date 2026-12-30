"""Write start.json: the settings list and the default house, so the page can draw before Python has loaded."""
import json
from engine.model import compute
from engine.params import SCHEMA

if __name__ == "__main__":
    with open("start.json", "w", encoding="utf-8") as f:
        json.dump(dict(schema=SCHEMA, result=compute()), f, ensure_ascii=False)
