"""Loopback-only SOCKS and HTTP fixtures for the Android emulator."""
from contextlib import ExitStack
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ipaddress
import selectors
import socket
import socketserver
import struct
from threading import Event, Thread

LOOPBACK = "127.0.0.1"
EMULATOR_HOST = "10.0.2.2"
ENTRY_PORT, EXIT_PORT, PAGE_PORT = 19081, 19082, 19083
blocked = {hop: Event() for hop in ("entry", "exit")}


class SocksRequest(socketserver.StreamRequestHandler):
    def handle(self):
        self.request.settimeout(8)
        header = self.rfile.read(2)
        if len(header) != 2 or header[0] != 5:
            return
        if 0 not in self.rfile.read(header[1]):
            return
        self.wfile.write(b"\x05\x00")
        header = self.rfile.read(4)
        if len(header) != 4 or header[:3] != b"\x05\x01\x00":
            return

        match header[3]:
            case 1:
                address = socket.inet_ntop(socket.AF_INET, self.rfile.read(4))
            case 3:
                length = self.rfile.read(1)
                if not length:
                    return
                address = self.rfile.read(length[0]).decode("ascii")
            case 4:
                ipv6 = ipaddress.IPv6Address(self.rfile.read(16))
                address = str(ipv6.ipv4_mapped or ipv6)
            case _:
                return
        port_bytes = self.rfile.read(2)
        if len(port_bytes) != 2:
            return
        target = (address, struct.unpack("!H", port_bytes)[0])
        if target != self.server.expected_target:
            print(f"{self.server.hop} rejected {target[0]}:{target[1]}", flush=True)
            self.wfile.write(b"\x05\x02\x00\x01" + bytes(6))
            return

        if blocked[self.server.hop].is_set():
            print(f"{self.server.hop} intentionally unavailable", flush=True)
            self.wfile.write(b"\x05\x05\x00\x01" + bytes(6))
            return

        with socket.create_connection((LOOPBACK, target[1]), timeout=5) as upstream:
            print(f"{self.server.hop} connected to {target[0]}:{target[1]}", flush=True)
            self.wfile.write(b"\x05\x00\x00\x01" + bytes(6))
            with selectors.DefaultSelector() as ready:
                ready.register(self.request, selectors.EVENT_READ, upstream)
                ready.register(upstream, selectors.EVENT_READ, self.request)
                while events := ready.select(timeout=8):
                    for event, _ in events:
                        data = event.fileobj.recv(8192)
                        if not data:
                            return
                        event.data.sendall(data)


class SocksServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


class TestPage(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/uralvpn-health":
            print("page received /uralvpn-health", flush=True)
            self.send_response(204)
            self.end_headers()
            return
        control = {
            "/control/block-entry": (blocked["entry"], True),
            "/control/block-exit": (blocked["exit"], True),
            "/control/restore-entry": (blocked["entry"], False),
            "/control/restore-exit": (blocked["exit"], False),
        }.get(self.path)
        if control:
            flag, enabled = control
            flag.set() if enabled else flag.clear()
            self.send_response(204)
            self.end_headers()
            return
        if self.path not in {
            "/uralvpn-direct", "/uralvpn-e2e", "/uralvpn-entry-down",
            "/uralvpn-exit-down", "/uralvpn-restored",
        }:
            self.send_error(404)
            return
        body = b"uralvpn-chain-ok"
        print(f"page received {self.path}", flush=True)
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


with ExitStack() as fixtures:
    for port, hop, expected in [
        (ENTRY_PORT, "entry", (EMULATOR_HOST, EXIT_PORT)),
        (EXIT_PORT, "exit", (EMULATOR_HOST, PAGE_PORT)),
    ]:
        server = fixtures.enter_context(SocksServer((LOOPBACK, port), SocksRequest))
        server.hop = hop
        server.expected_target = expected
        Thread(target=server.serve_forever, daemon=True).start()

    page = fixtures.enter_context(ThreadingHTTPServer((LOOPBACK, PAGE_PORT), TestPage))
    print("fixtures ready", flush=True)
    page.serve_forever()
