#!/usr/bin/env python3
"""GPS Studio: set a USB-connected iPhone's simulated location from your Mac."""
import asyncio, json, math, sys, threading, time, webbrowser
from contextlib import asynccontextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PORT = 8765
DEMO = "--demo" in sys.argv          # try the UI without a phone
HERE = Path(__file__).resolve().parent
LOCK = threading.Lock()
S = {"connected": False, "message": "Looking for your iPhone...", "mode": "idle",
     "pos": None, "path": [], "cum": [], "travelled": 0.0, "speed": 5.0,
     "loop": False, "paused": False, "clear": False}


def dist(a, b):
    """Metres between two [lat, lon] points."""
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    dp, dl = p2 - p1, math.radians(b[1] - a[1])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371000 * math.asin(min(1, math.sqrt(h)))


def wrap(lon):
    return (lon + 180) % 360 - 180


def point_at(d):
    path, cum = S["path"], S["cum"]
    for i in range(1, len(path)):
        if d <= cum[i]:
            a, b = path[i - 1], path[i]
            f = (d - cum[i - 1]) / ((cum[i] - cum[i - 1]) or 1)
            return [a[0] + (b[0] - a[0]) * f, wrap(a[1] + wrap(b[1] - a[1]) * f)]
    return path[-1]


def advance(dt):
    if S["mode"] != "route" or S["paused"]:
        return
    total = S["cum"][-1]
    d = S["travelled"] + S["speed"] / 3.6 * dt
    if d >= total:
        if S["loop"] and total > 0:
            d %= total
        else:
            d, S["mode"] = total, "hold"
    S["travelled"] = d
    S["pos"] = point_at(d)


def clean(p):
    lat, lon = float(p[0]), float(p[1])
    if not (-90 <= lat <= 90 and math.isfinite(lon)):
        raise ValueError("bad coordinates")
    return [lat, wrap(lon)]


def command(name, data):
    with LOCK:
        if name == "teleport":
            S.update(mode="hold", pos=clean(data["pos"]), paused=False, clear=False)
        elif name == "route":
            path = [clean(p) for p in data["path"]]
            if len(path) < 2:
                raise ValueError("a route needs at least 2 points")
            cum = [0.0]
            for a, b in zip(path, path[1:]):
                cum.append(cum[-1] + dist(a, b))
            S.update(mode="route", path=path, cum=cum, travelled=0.0, pos=path[0],
                     paused=False, clear=False)
        elif name == "settings":
            if "speed" in data:
                S["speed"] = min(1000.0, max(0.5, float(data["speed"])))
            if "loop" in data:
                S["loop"] = bool(data["loop"])
            if "paused" in data:
                S["paused"] = bool(data["paused"])
        elif name == "reset":
            S.update(mode="idle", pos=None, paused=False, clear=True)
        else:
            raise ValueError("unknown command")


def status():
    with LOCK:
        total = S["cum"][-1] if S["cum"] else 0
        out = {k: S[k] for k in ("connected", "message", "mode", "pos", "travelled", "speed", "paused")}
        out["total"] = total
        return out


class FakeSim:
    async def set(self, lat, lon): pass
    async def clear(self): pass


@asynccontextmanager
async def open_phone():
    if DEMO:
        yield FakeSim()
        return
    from pymobiledevice3.remote.rsd_tunnel import PreferredRsdTunnel
    from pymobiledevice3.services.dvt.instruments.dvt_provider import DvtProvider
    from pymobiledevice3.services.dvt.instruments.location_simulation import LocationSimulation
    async with PreferredRsdTunnel(serial=None) as rsd:
        async with DvtProvider(rsd) as dvt, LocationSimulation(dvt) as sim:
            yield sim


async def phone_loop(stop):
    while not stop.is_set():
        try:
            async with open_phone() as sim:
                with LOCK:
                    S.update(connected=True, message="Demo mode (no phone)" if DEMO else "iPhone connected")
                last, sent_at, sent = time.monotonic(), 0.0, None
                try:
                    while not stop.is_set():
                        now = time.monotonic()
                        with LOCK:
                            advance(now - last)
                            pos, clear = S["pos"], S["clear"]
                        last = now
                        if clear:
                            await asyncio.wait_for(sim.clear(), 10)
                            with LOCK:
                                S["clear"] = False
                            sent = None
                        elif pos and (pos != sent or now - sent_at > 4):
                            await asyncio.wait_for(sim.set(*pos), 10)
                            sent, sent_at = pos, now
                        await asyncio.sleep(0.5)
                finally:
                    if stop.is_set() and sent:
                        await asyncio.wait_for(sim.clear(), 5)
        except Exception as e:
            print("Phone error:", repr(e))
            with LOCK:
                S.update(connected=False, message=f"Not connected: {type(e).__name__}. Plug in, unlock and trust this Mac.")
            await asyncio.sleep(3)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args): pass

    def send(self, code, body, kind="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def local(self):
        # Only answer to this computer's own address (blocks other websites).
        return self.headers.get("Host") in (f"127.0.0.1:{PORT}", f"localhost:{PORT}")

    def do_GET(self):
        if not self.local():
            return self.send(403, b"{}")
        if self.path == "/":
            return self.send(200, (HERE / "index.html").read_bytes(), "text/html; charset=utf-8")
        if self.path == "/status":
            return self.send(200, json.dumps(status()).encode())
        self.send(404, b"{}")

    def do_POST(self):
        if not self.local() or self.headers.get("Content-Type") != "application/json":
            return self.send(403, b"{}")
        try:
            data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            command(self.path.strip("/"), data)
            self.send(200, json.dumps(status()).encode())
        except Exception as e:
            self.send(400, json.dumps({"error": str(e)}).encode())


def main():
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    stop = threading.Event()
    worker = threading.Thread(target=lambda: asyncio.run(phone_loop(stop)), daemon=True)
    worker.start()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{PORT}"
    print(f"GPS Studio running at {url}  (Ctrl+C to quit and restore real location)")
    if "--no-browser" not in sys.argv:
        webbrowser.open(url)
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nRestoring real location...")
        stop.set()
        worker.join(8)
        server.shutdown()


if __name__ == "__main__":
    main()
