import sys
import tempfile
import webbrowser
from pathlib import Path

from . import page

path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.mkdtemp())/"creature-maker.html"
path.write_text(page(), encoding="utf-8")
print(path)
if len(sys.argv) < 2:
    webbrowser.open(path.as_uri())
