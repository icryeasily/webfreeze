import unittest
from io import BytesIO
from PIL import Image
from webfreeze.visual import compare_pixels

def png(image):
    buffer=BytesIO(); image.save(buffer,format='PNG');return buffer.getvalue()

class VisualTests(unittest.TestCase):
    def test_exact(self):
        a=png(Image.new('RGB',(10,10),'white')); r=compare_pixels(a,a)
        self.assertEqual(r['matching_percent'],100);self.assertEqual(r['exact_percent'],100);self.assertIsNone(r['changed_bbox'])
    def test_changed_pixel(self):
        a=Image.new('RGB',(10,10),'white');b=a.copy();b.putpixel((3,4),(0,255,255));r=compare_pixels(png(a),png(b))
        self.assertEqual(r['changed_pixels'],1);self.assertEqual(r['matching_percent'],99);self.assertEqual(r['changed_bbox'],(3,4,4,5))
        with Image.open(BytesIO(r['diff_png'])) as d:self.assertEqual(d.getpixel((3,4)),(181,50,45))
    def test_tolerance(self):
        a=png(Image.new('RGB',(2,2),(100,100,100)));b=png(Image.new('RGB',(2,2),(116,100,100)));r=compare_pixels(a,b)
        self.assertEqual(r['matching_percent'],100);self.assertEqual(r['exact_percent'],0)
    def test_different_sizes(self):
        with self.assertRaises(ValueError):compare_pixels(png(Image.new('RGB',(1,2))),png(Image.new('RGB',(2,1))))

import os
from playwright.sync_api import sync_playwright
from webfreeze.visual import audit
from webfreeze.engine import build_archive

@unittest.skipUnless(os.environ.get('WEBFREEZE_BROWSER_TEST')=='1','Opt-in Chromium render test')
class VisualBrowserTests(unittest.TestCase):
    def test_offline_render(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(headless=True,executable_path=os.environ.get('WEBFREEZE_CHROMIUM') or None)
            try:
                page=browser.new_page(viewport={'width':390,'height':900},device_scale_factor=1)
                html='<html><head><style>body{background:#eee}h1{color:#264c39}</style></head><body><h1>Archive test</h1></body></html>'
                page.set_content(html)
                archive,_=build_archive(html,'https://example.com',{})
                result=audit(browser,page.screenshot(),archive,390)
                self.assertEqual(result['status'],'ok');self.assertEqual(result['blocked_requests'],0)
                self.assertGreater(result['matching_percent'],0);self.assertLess(result['matching_percent'],100)
                self.assertTrue(result['diff'].startswith('data:image/png;base64,'))
            finally: browser.close()
