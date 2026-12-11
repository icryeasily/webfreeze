"""Optional browser smoke test with a controlled local fixture; no real website required."""
import os, threading, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch
from playwright.sync_api import sync_playwright, Error
from webfreeze import engine, server

class Fixture(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path=='/style.css': body=b'h1 { color: rgb(20, 90, 50); }'; mime='text/css'
        else: body=b'<html><head><link rel="stylesheet" href="/style.css"></head><body><h1>Test archive</h1><script>document.body.append("Rendered by JavaScript")</script></body></html>'; mime='text/html'
        self.send_response(200);self.send_header('Content-Type',mime);self.end_headers();self.wfile.write(body)
    def log_message(self,*a): pass

@unittest.skipUnless(os.environ.get('WEBFREEZE_BROWSER_TEST')=='1','Opt-in browser smoke test')
class BrowserTests(unittest.TestCase):
    def test_capture_and_ui(self):
        fixture=ThreadingHTTPServer(('127.0.0.1',0),Fixture);threading.Thread(target=fixture.serve_forever,daemon=True).start()
        studio=ThreadingHTTPServer(('127.0.0.1',0),server.Handler); old=server.PORT;server.PORT=studio.server_port;threading.Thread(target=studio.serve_forever,daemon=True).start()
        try:
            # Local targets are permitted ONLY for this controlled test fixture.
            with patch.object(engine,'public_url',side_effect=lambda u:u if u.startswith(f'http://127.0.0.1:{fixture.server_port}/') else (_ for _ in ()).throw(ValueError('Blocked'))):
                with sync_playwright() as pw:
                    b=pw.chromium.launch(headless=True,executable_path=os.environ.get('WEBFREEZE_CHROMIUM') or None)
                    page=b.new_page(viewport={'width':1360,'height':1000},accept_downloads=True)
                    try:page.goto(f'http://127.0.0.1:{studio.server_port}/')
                    except Error as e:
                        if 'ERR_BLOCKED_BY_ADMINISTRATOR' in str(e):
                            b.close();self.skipTest('Chromium environment policy blocks local HTTP URLs')
                        raise
                    if os.environ.get('WEBFREEZE_SCREENSHOT'):page.screenshot(path=os.environ['WEBFREEZE_SCREENSHOT'],full_page=True)
                    page.locator('#mode').select_option('page');page.locator('#url').fill(f'http://127.0.0.1:{fixture.server_port}/');page.locator('#authorized').check();page.locator('#captureBtn').click();page.locator('#output').wait_for(timeout=45000)
                    frame=page.frame_locator('#preview');frame.locator('h1').wait_for();self.assertEqual(frame.locator('h1').inner_text(),'Test archive');self.assertEqual(frame.locator('h1').evaluate('(el)=>getComputedStyle(el).color'),'rgb(20, 90, 50)');self.assertIn('Rendered by JavaScript',frame.locator('body').inner_text());self.assertEqual(frame.locator('script').count(),0)
                    with page.expect_download() as download:page.locator('#download').click()
                    self.assertTrue(download.value.suggested_filename.endswith('.html'));b.close()
        finally:
            fixture.shutdown();fixture.server_close();studio.shutdown();studio.server_close();server.PORT=old
