"""The creature maker: one page, built from its three files. `python -m creature.maker` writes and opens it."""
from pathlib import Path

HERE = Path(__file__).resolve().parent


def page():
    text = (HERE/"page.html").read_text(encoding="utf-8")
    for mark, name in (("/*PLANS*/", "plans.js"), ("/*SOLVE*/", "solve.js")):
        text = text.replace(mark, (HERE/name).read_text(encoding="utf-8"))
    return text
