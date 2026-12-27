import json
import threading
import unittest
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[2]


class QuietHandler(SimpleHTTPRequestHandler):
    def translate_path(self, path):
        parsed = urlsplit(path)
        relative = parsed.path
        if relative == '/dinner' or relative.startswith('/dinner/'):
            relative = relative[len('/dinner'):]
        return super().translate_path(urlunsplit(('', '', relative, parsed.query, parsed.fragment)))

    def log_message(self, *_args):
        pass


class AppTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        handler = lambda *args, **kwargs: QuietHandler(*args, directory=str(ROOT), **kwargs)
        cls.server = ThreadingHTTPServer(('127.0.0.1', 0), handler)
        cls.server_thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.server_thread.start()
        cls.port = cls.server.server_address[1]
        cls.playwright = sync_playwright().start()
        cls.browser = cls.playwright.chromium.launch(headless=True)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.playwright.stop()
        cls.server.shutdown()
        cls.server.server_close()
        cls.server_thread.join()

    def setUp(self):
        self.external = []
        self.errors = []
        self.context = self.browser.new_context(viewport={'width': 390, 'height': 844}, has_touch=True,
                                                timezone_id='Asia/Taipei')
        self.addCleanup(self.context.close)
        self.allow_line = False
        self.page = self.context.new_page()
        self.page.set_default_timeout(5000)
        self.page.clock.install(time='2026-12-27T19:00:00+08:00')
        local_prefix = f'http://127.0.0.1:{self.port}/'

        def route_request(route):
            if route.request.url.startswith(local_prefix):
                route.continue_()
            elif self.allow_line and route.request.url.startswith('https://line.me/'):
                route.fulfill(status=200, content_type='text/html', body='<!doctype html><title>LINE test stub</title>')
            else:
                self.external.append(route.request.url)
                route.abort()

        self.context.route('**/*', route_request)
        self.page.on('pageerror', lambda error: self.errors.append(str(error)))

    def tearDown(self):
        self.assertEqual(self.errors, [], f'page errors: {self.errors}')
        self.assertEqual(self.external, [], f'external requests: {self.external}')

    def open(self):
        self.page.goto(f'http://127.0.0.1:{self.port}/dinner/')

    def tab(self, name):
        self.page.get_by_role('navigation', name='頁面').get_by_role('button', name=name, exact=True).click()

    def add(self, *names):
        for name in names:
            self.page.locator('#new-name').fill(name)
            self.page.locator('#add-member').click()

    def saved(self):
        raw = self.page.evaluate("localStorage.getItem('dinner-split')")
        return json.loads(raw) if raw is not None else None

    def seed(self, **overrides):
        state = {
            'date': '12/27', 'members': [{'id': '1', 'name': '小明'}, {'id': '2', 'name': '小華'}],
            'items': [{'id': '3', 'name': '牛排', 'amount': '100', 'who': ['1', '2']},
                      {'id': '4', 'name': '火鍋', 'amount': '200', 'who': ['1', '2']},
                      {'id': '5', 'name': '飲料', 'amount': '300', 'who': ['1', '2']}],
            'service': 'none', 'custom': '', 'discount': '', 'multi': False, 'payer': None,
            'paid': {}, 'reminders': [], 'nextId': 6,
        }
        state.update(overrides)
        encoded = json.dumps(json.dumps(state, ensure_ascii=False))
        self.page.add_init_script("if (!localStorage.getItem('dinner-split')) localStorage.setItem('dinner-split', " + encoded + ")")

    def main_text(self):
        return self.page.locator('#main').inner_text().strip()

    def keys(self, value):
        for key in value:
            self.page.get_by_role('button', name=key, exact=True).click()

    def who(self, *names):
        for name in names:
            self.page.get_by_role('group', name='誰吃的').get_by_role('button', name=name, exact=True).click()

    def dish(self, amount, *names, name=''):
        if name:
            self.page.locator('#dish-name').fill(name)
        self.keys(amount)
        self.who(*names)
        self.page.locator('#save').click()
