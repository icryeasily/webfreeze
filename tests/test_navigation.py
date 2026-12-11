import os, unittest, tempfile
from pathlib import Path
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright, Error
from webfreeze.engine import build_archive
from webfreeze.collection import reader
from webfreeze.navigation import content_target

ROOT='https://portfolio.example/'
def demo():
    pages=[]
    for path,body in [('', '<h1>Home</h1><a href="/projects">Projects</a><a href="/missing">Missing</a><a href="https://outside.example/">External</a><a href="/login">Login</a><script>window.bad=true</script>'),('projects','<h1>Projects</h1><a href="/"><img alt="Home logo" src="data:image/svg+xml,%3Csvg%20xmlns=%22http://www.w3.org/2000/svg%22/%3E"></a><a href="/work#spec">Project one</a><div role="link" data-href="/">Back home</div>'),('work','<h1>Project one</h1><div style="height:1600px"></div><h2 id="spec">Specifications</h2><a href="/projects">All projects</a>')]:
        url=ROOT+path;html,_=build_archive(body,url,{})
        pages.append((html,{'url':url,'title':path or 'Home'}))
    report={};return reader(pages,report=report),report

class NavigationTests(unittest.TestCase):
    def test_targets(self):
        for ref in ('https://outside.example/','/login','/%6cogin','/account','/work?token=abc','javascript:alert(1)','//u:p@portfolio.example/x'):
            self.assertIsNone(content_target(ROOT,ref),ref)
        self.assertEqual(content_target(ROOT,'/work#spec'),ROOT+'work#spec')
    def test_report_and_metadata(self):
        html,report=demo();self.assertEqual(report['navigation_resolved'],5);self.assertEqual(report['navigation_unresolved'],1)
        soup=BeautifulSoup(html,'html.parser');first=BeautifulSoup(soup.template.get_text() or soup.template.string,'html.parser')
        self.assertEqual(first.find('a',string='Projects')['data-wf-route'],'#page-2')
        self.assertFalse(first.find('a',string='External').has_attr('href'))
        self.assertEqual(first.find('a',string='Missing')['aria-disabled'],'true')
        self.assertEqual(len(first.find_all('script')),1)
    def test_redirect_alias(self):
        a,_=build_archive('<a href="/old">Old</a>',ROOT,{})
        b,_=build_archive('<h1>New</h1>',ROOT+'new',{})
        report={};reader([(a,{'url':ROOT}),(b,{'url':ROOT+'new'})],{ROOT+'old':ROOT+'new'},report=report)
        self.assertEqual(report['navigation_resolved'],1)
    def test_untrusted_navigation_metadata_removed(self):
        a,_=build_archive('<div data-wf-route="#page-2" data-wf-target="/x">fake</div>',ROOT,{})
        self.assertNotIn('data-wf-',a)

@unittest.skipUnless(os.environ.get('WEBFREEZE_BROWSER_TEST')=='1','Opt-in Chromium render test')
class NavigationBrowserTests(unittest.TestCase):
    def test_real_navigation_offline(self):
        html,_=demo()
        with sync_playwright() as pw:
            b=pw.chromium.launch(headless=True,executable_path=os.environ.get('WEBFREEZE_CHROMIUM') or None)
            try:
                c=b.new_context(offline=True);p=c.new_page();requests=[];p.on('request',lambda r:requests.append(r.url));p.set_content(html)
                frame=p.frame_locator('main iframe');frame.get_by_role('heading',name='Home').wait_for()
                frame.get_by_role('link',name='Projects').click();frame.get_by_role('heading',name='Projects').wait_for()
                frame.get_by_role('link',name='Home logo').click();frame.get_by_role('heading',name='Home').wait_for()
                p.go_back();frame.get_by_role('heading',name='Projects').wait_for()
                frame.get_by_role('link',name='Project one').click();frame.get_by_role('heading',name='Specifications').wait_for()
                self.assertTrue(p.url.endswith('#page-3/spec'))
                self.assertGreater(frame.locator('#spec').evaluate('el=>el.ownerDocument.defaultView.scrollY'),0)
                p.go_back();frame.get_by_role('heading',name='Projects').wait_for();p.go_forward();frame.get_by_role('heading',name='Project one').wait_for()
                self.assertFalse(any(u.startswith(('https:','http:')) for u in requests));self.assertFalse(frame.locator('body').evaluate('()=>!!window.bad'))
            finally:b.close()
    def test_downloaded_file(self):
        html,_=demo()
        with tempfile.TemporaryDirectory() as d,sync_playwright() as pw:
            path=Path(d)/'archive.html';path.write_text(html,encoding='utf-8');b=pw.chromium.launch(headless=True,executable_path=os.environ.get('WEBFREEZE_CHROMIUM') or None)
            try:
                p=b.new_context(offline=True).new_page()
                try:p.goto(path.as_uri())
                except Error as e:
                    if 'ERR_BLOCKED_BY_ADMINISTRATOR' in str(e):self.skipTest('Chromium environment policy blocks file URLs')
                    raise
                f=p.frame_locator('main iframe');f.get_by_role('link',name='Projects').click(timeout=5000);f.get_by_role('heading',name='Projects').wait_for(timeout=5000)
            finally:b.close()

    def test_sandboxed_preview(self):
        from html import escape
        html,_=demo()
        with sync_playwright() as pw:
            b=pw.chromium.launch(headless=True,executable_path=os.environ.get('WEBFREEZE_CHROMIUM') or None)
            try:
                p=b.new_context(offline=True).new_page();p.set_content('<iframe id="preview" style="width:900px;height:650px" sandbox="allow-scripts" srcdoc="'+escape(html,quote=True)+'"></iframe>')
                f=p.frame_locator('#preview').frame_locator('main iframe');f.get_by_role('link',name='Projects').click(timeout=5000);f.get_by_role('heading',name='Projects').wait_for(timeout=5000)
            finally:b.close()
