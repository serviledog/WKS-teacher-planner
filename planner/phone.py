"""Use on your phone (14 December 2026).

When the teacher switches it on, a second, limited server answers on this computer's Wi-Fi address, so a phone on the
same network can open Today. The phone signs in once with its own key (in a QR code); it can read the timetable and
lesson plans and mark a lesson taught, nothing else: no learner information, no settings, no imports or exports.
Switching it off stops that server; "Sign out all phones" makes a new key.
"""
import ipaddress, json, secrets, socket, threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import qr

DEFAULT_PORT = 8766
# What a phone may ask for, besides the page's own files.
PHONE_GET = {'/api/state', '/api/week', '/api/workspace', '/school-badge'}
PHONE_POST = {'/api/change/lesson-outcome'}


def local_address():
    """This computer's address on the local network (no traffic is sent)."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(('10.255.255.255', 1))
            address = s.getsockname()[0]
    except OSError:
        address = ''
    if not address or address.startswith('127.'):
        try:
            address = next((a for a in socket.gethostbyname_ex(socket.gethostname())[2] if not a.startswith('127.')), '')
        except OSError:
            address = ''
    return address


def ip_host(host, port):
    """A Host header made of an IPv4 address and this port (names are refused, against DNS rebinding)."""
    name, _, given = host.rpartition(':')
    try:
        return given == str(port) and ipaddress.ip_address(name).version == 4
    except ValueError:
        return False


class PhoneServer(ThreadingHTTPServer):
    """The limited server. It shares the planner's stores; it has its own key."""
    phone = True
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address, handler, main, key):
        self.main, self.token = main, key
        super().__init__(address, handler)

    def __getattr__(self, name):
        if name in ('main', 'token'):
            raise AttributeError(name)
        return getattr(self.main, name)

    @property
    def active_at(self):
        return self.main.active_at

    @active_at.setter
    def active_at(self, value):
        self.main.active_at = value


class Manager:
    def __init__(self, main, handler, folder):
        self.main, self.handler, self.folder = main, handler, Path(folder)
        self.server = self.thread = None
        self.error = ''
        self.lock = threading.Lock()

    @property
    def settings_path(self):
        return self.folder / 'phone.json'

    def settings(self):
        try:
            data = json.loads(self.settings_path.read_text(encoding='utf-8'))
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def save(self, data):
        self.settings_path.write_text(json.dumps(data), encoding='utf-8')

    def key(self, renew=False):
        path = self.folder / 'phone.key'
        if renew or not path.exists():
            path.write_text(secrets.token_urlsafe(32), encoding='utf-8')
        return path.read_text(encoding='utf-8').strip()

    def start(self):
        with self.lock:
            if self.server:
                return
            port = self.settings().get('port') or DEFAULT_PORT
            server = None
            for chosen in (port, 0):
                try:
                    server = PhoneServer(('0.0.0.0', chosen), self.handler, self.main, self.key())
                    break
                except OSError as exc:
                    self.error = f'This computer would not share the planner on the network ({exc.strerror or exc}).'
            if not server:
                return
            self.error = ''
            self.save({**self.settings(), 'enabled': True, 'port': server.server_port})
            self.server = server
            self.thread = threading.Thread(target=server.serve_forever, daemon=True)
            self.thread.start()

    def stop(self, remember=True):
        with self.lock:
            if self.server:
                self.server.shutdown()
                self.server.server_close()
            self.server = self.thread = None
            if remember:
                self.save({**self.settings(), 'enabled': False})

    def resume(self):
        """At start: share again if the teacher left it on."""
        if self.settings().get('enabled'):
            self.start()

    def change(self, value):
        if not isinstance(value, dict):
            raise ValueError('Invalid request.')
        if value.get('new_key'):
            running = bool(self.server)
            self.stop(remember=False)
            self.key(renew=True)
            if running:
                self.start()
        if 'enabled' in value:
            if not isinstance(value['enabled'], bool):
                raise ValueError('Choose on or off.')
            self.start() if value['enabled'] else self.stop()
        return self.status()

    def status(self):
        running = bool(self.server)
        address = local_address() if running else ''
        link = f'http://{address}:{self.server.server_port}/open?key={self.key()}' if running and address else ''
        return {'enabled': running, 'error': self.error if not running else ('' if address else
                'This computer is not connected to a network, so a phone cannot reach it.'),
                'address': f'http://{address}:{self.server.server_port}' if link else '',
                'link': link, 'qr': qr.svg(link, label='QR code for the phone link') if link else ''}
