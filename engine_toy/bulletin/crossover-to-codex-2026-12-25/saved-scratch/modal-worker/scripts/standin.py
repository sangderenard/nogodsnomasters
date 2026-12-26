"""Throwaway home end for the Modal transport test: a plain Nodus host (scratch copy of frontend_shell.exe) that keeps the
udp-host side of a hub on its own prefix at the broker, offers a rows cable on it, and looks at the peer's graph.
Prints each link's report when it changes; stops its host after --seconds.   python standin.py <prefix> <seconds>"""
import json, os, pathlib, secrets, socket, subprocess, sys, threading, time

HERE = pathlib.Path(__file__).resolve().parent
BROKER, PORT, KEY = "stichka.duckdns.org", 47710, "C:/Users/alber/.nodus/links/work.key"
prefix, seconds = sys.argv[1], int(sys.argv[2])
run = HERE / "run"; run.mkdir(exist_ok=True)
for old in run.glob("home.canvas*"):
    if old.is_file(): old.unlink()
token = secrets.token_urlsafe(24); (run / "console.token").write_text(token)
env = dict(os.environ, PATH=f"{HERE / 'bin'};{os.environ['PATH']}", HOUSE_RUN_GRAPH=str(run / "graph.html"), HOUSE_RUN_ID="standin", HOUSE_RUN_LABEL="modal transport stand-in")
at = f"{BROKER}:{PORT}"
host = subprocess.Popen([str(HERE / "bin" / "frontend_shell.exe"), "--canvas", str(run / "home.canvas"), "--new-canvas", "--offscreen", "--rate", "60",
                         "--console-port", "0", "--console-token-file", str(run / "console.token"),
                         "--keep-link", f"modal:udp-host:{at}:{prefix}:{KEY}", "--keep-link", f"modalrows:udp-host:{at}:{prefix}.rows:{KEY}",
                         "--hub-offer", f"modal:modalrows:udp:{at}", "--view-graph", "modal:2000:Modal", "--share-graph", "modal"],
                        cwd=run, env=env, stdout=subprocess.PIPE, stderr=open(run / "host.err.log", "w"), text=True)
print("host pid", host.pid, flush=True)
try:
    ready = json.loads(host.stdout.readline())
    threading.Thread(target=lambda: [None for _ in host.stdout], daemon=True).start()
    time.sleep(12)   # with a graph report the first steps are slow and the console refuses an action it cannot place in 5 s
    sock = socket.create_connection(("127.0.0.1", ready["console_port"]), timeout=20); f = sock.makefile("rb")
    sock.sendall(f"HELLO nodus-console/2 {token}\n".encode()); assert f.readline().startswith(b"OK")

    def action(**request):
        sock.sendall(b"SNAPSHOT\n"); head = f.readline().decode().split(); f.read(int(head[2]) + 1); f.readline()
        body = json.dumps(dict(request, expected_revision=int(head[1]))).encode()
        sock.sendall(f"ACTION {len(body)}\n".encode() + body); head = f.readline().decode().split()
        return json.loads(f.read(int(head[2])))

    began, last = time.monotonic(), None
    while time.monotonic() - began < seconds and host.poll() is None:
        now = {}
        for link in ("modal", "modalrows"):
            r = action(op="link_report", id=link).get("link") or {}
            now[link] = {k: r.get(k) for k in ("state", "reason", "control_sent", "control_received", "bulk_tensors_sent", "bulk_tensors_received") if r.get(k) is not None}
        states = {k: (v.get("state"), v.get("reason")) for k, v in now.items()}
        if states != last:
            print(time.strftime("%H:%M:%S"), round(time.monotonic() - began, 1), json.dumps(now), flush=True); last = states
        time.sleep(1.0)
    print(time.strftime("%H:%M:%S"), "final", json.dumps(now), flush=True)
finally:
    host.terminate()
    try: host.wait(timeout=20)
    except subprocess.TimeoutExpired: host.kill()
    print("host exit", host.returncode, flush=True)
