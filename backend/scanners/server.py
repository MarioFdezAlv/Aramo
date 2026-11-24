"""Private, sequential scan service. No database access, no host mounts, no public port."""
import hmac
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import multiprocessing
import os

from scanners.engine import scan_category
from scanners.network import domain_name, selector_name
from scanners.core import ScanError

TOKEN = os.environ['SCANNER_TOKEN']


def child_scan(pipe, domain, selector, category):
    try:
        pipe.send_bytes(json.dumps(scan_category(domain, selector, category)).encode())
    finally:
        pipe.close()


def bounded_scan(domain, selector, category, timeout=40):
    # Network read timeouts alone don't stop a slow trickle of header bytes.
    # A separate process imposes a hard wall-clock limit for each category.
    ctx = multiprocessing.get_context('spawn')
    receiver, sender = ctx.Pipe(duplex=False)
    child = ctx.Process(target=child_scan, args=(sender, domain, selector, category))
    child.start()
    sender.close()
    try:
        if not receiver.poll(timeout):
            raise ScanError('Tiempo máximo de categoría agotado.')
        return receiver.recv_bytes(maxlength=512 * 1024)
    finally:
        receiver.close()
        child.join(timeout=1)
        if child.is_alive():
            child.kill()
            child.join(timeout=2)


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(5)

    def do_POST(self):
        if self.path != '/scan' or not hmac.compare_digest(self.headers.get('Authorization', ''), 'Bearer ' + TOKEN):
            self.send_error(403)
            return
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= 2048:
                raise ValueError
            data = json.loads(self.rfile.read(size))
            domain_name(data['domain'])
            selector_name(data.get('selector', ''))
            category = data['category']
            if category not in {'dns', 'email', 'tls', 'http', 'spf', 'dmarc', 'dkim'}:
                raise ValueError
        except (ValueError, KeyError, TypeError, ScanError):
            self.send_error(400)
            return
        try:
            body = bounded_scan(data['domain'], data.get('selector', ''), category)
        except (ScanError, OSError, EOFError):
            self.send_error(503)
            return
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        pass  # Don't log submitted domains, tokens or user identifiers.


if __name__ == '__main__':
    HTTPServer(('0.0.0.0', 9000), Handler).serve_forever()
