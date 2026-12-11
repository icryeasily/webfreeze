import os, unittest, json
from io import BytesIO
from zipfile import ZipFile
from unittest.mock import patch
from bs4 import BeautifulSoup
from webfreeze.collection import candidates, collect, reader, archive_zip
from webfreeze.engine import build_archive, DYNAMIC_SNAPSHOT
from playwright.sync_api import sync_playwright

class CollectionTests(unittest.TestCase):
    def test_links(self):
        links=['/about#x','/about','https://other.example/x','/login','/x?token=123','/logout','/docs','mailto:x@example.com','/file.pdf','https://u:p@example.com/secret']
        self.assertEqual(list(candidates('https://example.com/',links)),['https://example.com/about','https://example.com/docs'])
    def test_collection_limits_and_failures(self):
        def fixture(url,*a,**kw):
            if url.endswith('/bad'): raise ValueError('Fixture error')
            return '<h1>Archive</h1>',{'url':url,'title':'Page','bytes':16,'missing':0,'embedded':1,'links':['/bad','/one','/two']}
        with patch('webfreeze.collection.public_url'),patch('webfreeze.collection.capture',side_effect=fixture):
            html,stats,preview=collect('https://example.com/',limit=2)
        self.assertEqual(stats['page_count'],2);self.assertEqual(len(stats['errors']),1);self.assertEqual(stats['embedded'],2);self.assertIn('Archive',preview)
        soup=BeautifulSoup(html,'html.parser');self.assertEqual(len(soup.select('main section template')),2);self.assertEqual(len(soup.find_all('script')),1)
    def test_reader_escapes_title(self):
        result=reader([('<h1>x</h1>',{'url':'https://example.com','title':'"<script>alert(1)</script>'})]);s=BeautifulSoup(result,'html.parser');self.assertEqual(len(s.find_all('script')),1);self.assertEqual(s.section['data-title'],'"<script>alert(1)</script>')
    def test_zip_contains_report(self):
        with ZipFile(BytesIO(archive_zip('<p>ok</p>',{'visual':{'original':'BIG','status':'ok'},'links':['x']}))) as z:
            self.assertEqual(z.read('index.html'),b'<p>ok</p>');self.assertEqual(json.loads(z.read('capture.json')),{'visual':{'status':'ok'}});self.assertIsNone(z.testzip())
    def test_css_style_escape(self):
        html,_=build_archive('<link rel="stylesheet" href="x.css">','https://example.com/',{'https://example.com/x.css':(b'/* </STYLE><script>alert(1)</script> */','text/css')})
        self.assertIsNone(BeautifulSoup(html,'html.parser').script)

@unittest.skipUnless(os.environ.get('WEBFREEZE_BROWSER_TEST')=='1','Opt-in Chromium render test')
class CollectionBrowserTests(unittest.TestCase):
    def test_reader_offline_and_navigation(self):
        with sync_playwright() as pw:
            b=pw.chromium.launch(headless=True,executable_path=os.environ.get('WEBFREEZE_CHROMIUM') or None)
            try:
                c=b.new_context(offline=True,java_script_enabled=True); p=c.new_page()
                first,_=build_archive('<h1>First page</h1>','https://example.com/',{})
                second,_=build_archive('<h1>Second page</h1>','https://example.com/two',{})
                p.set_content(reader([(first,{'url':'https://example.com/','title':'First'}),(second,{'url':'https://example.com/two','title':'Second'})]))
                p.frame_locator('#page-1 iframe').locator('h1').wait_for(timeout=5000)
                p.locator('summary').click();p.get_by_role('link',name='02 · Second').click();p.frame_locator('#page-2 iframe').locator('h1').wait_for(timeout=5000)
                self.assertEqual(p.frame_locator('#page-2 iframe').locator('h1').inner_text(),'Second page')
            finally:b.close()
    def test_dynamic_snapshot(self):
        with sync_playwright() as pw:
            b=pw.chromium.launch(headless=True,executable_path=os.environ.get('WEBFREEZE_CHROMIUM') or None)
            try:
                p=b.new_page();p.set_content('<canvas width="10" height="10"></canvas><style>body{color:red}</style>');p.evaluate('''() => {document.querySelector('canvas').getContext('2d').fillRect(0,0,10,10);document.styleSheets[0].insertRule('h1{color:blue}')}''')
                result=p.evaluate(DYNAMIC_SNAPSHOT);self.assertEqual(result['canvas'],1);self.assertEqual(result['stylesheets'],1);self.assertIn('data:image/png',p.content());self.assertIn('color: blue',p.content())
            finally:b.close()
