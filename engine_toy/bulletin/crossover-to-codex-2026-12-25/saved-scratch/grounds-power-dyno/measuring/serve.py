"""The real page and the real gateway handler, with a made-up player's belongings. Port 19890, this machine only."""
import sys, struct, threading, json
from pathlib import Path
sys.path[:0]=["F:/scratch/hl/tree/page","F:/scratch/hl/tree/page/tools"]
from http.server import ThreadingHTTPServer
from tests.test_house_remote_transport import TransportFixture
import house_remote as r
f=TransportFixture({"room":0,"name":"Shed","exits":[]},{})
f.port_directory=Path("F:/scratch/hl/items/data-ports.json")
page=Path(r.__file__).with_name("house_remote.html"); s=page.read_text(encoding="utf-8")
if "__hook" not in s:
    i=s.index("  // The work view: the photographs of the machines")
    s=s[:i]+"  window.__hook={showBelongings,play(){liveSession='1';liveMode=true;belt.hidden=carried.open.hidden=false;},slot:()=>liveSlot,clearBelongings};\n"+s[i:]
    page.write_text(s,encoding="utf-8")
Path("F:/scratch/hl/page/vcr").mkdir(exist_ok=True)
ThreadingHTTPServer(("127.0.0.1",19890),r.handler_for(f,Path("F:/scratch/hl/page/vcr"),True)).serve_forever()
