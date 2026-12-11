import unittest
from bs4 import BeautifulSoup
from webfreeze.engine import build_archive, public_url
class EngineTests(unittest.TestCase):
    def test_assets_and_safety(self):
        html='''<html><head><link rel="stylesheet" href="style.css"><script>alert(1)</script><meta http-equiv="refresh" content="0;url=https://bad.test"></head><body><img src="image.png" onerror="alert(1)"><a href="https://bad.test">link</a><form action="https://bad.test"><input value="secret"><button>Send</button></form></body></html>'''
        assets={'https://example.test/style.css':(b'body{background:url(image.png)}','text/css'),'https://example.test/image.png':(b'PNG','image/png')}
        output,stats=build_archive(html,'https://example.test/',assets)
        s=BeautifulSoup(output,'html.parser')
        self.assertEqual(stats['embedded'],2);self.assertEqual(stats['missing'],0)
        self.assertIn('data:image/png;base64,',str(s.style));self.assertTrue(s.img['src'].startswith('data:image/png'))
        self.assertIsNone(s.script);self.assertIsNone(s.form);self.assertFalse(s.a.has_attr('href'));self.assertFalse(s.input.has_attr('value'));self.assertTrue(s.input.has_attr('disabled'));self.assertFalse(s.img.has_attr('onerror'))
        self.assertIn('Offline archive',output);self.assertIn('Content-Security-Policy',output)
    def test_missing(self):
        out,stats=build_archive('<img src="x.png">','https://example.test/',{})
        self.assertEqual(stats['missing'],1);self.assertIn('data:,',out)
    def test_password(self):
        with self.assertRaises(ValueError):build_archive('<input type="password">','https://example.test/',{})
    def test_private(self):
        for url in ['http://127.0.0.1','http://169.254.169.254','file:///etc/passwd','http://localhost','https://user:pass@example.com','http://[::1]']:
            with self.subTest(url=url),self.assertRaises(ValueError):public_url(url)
if __name__=='__main__': unittest.main()
