import json, threading, unittest, http.client, base64
from io import BytesIO
from zipfile import ZipFile
from http.server import ThreadingHTTPServer
from unittest.mock import patch
from webfreeze import server

class ServerTests(unittest.TestCase):
    def setUp(self):
        self.httpd=ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
        self.old=server.PORT;server.PORT=self.httpd.server_port
        self.thread=threading.Thread(target=self.httpd.serve_forever,daemon=True);self.thread.start()
    def tearDown(self):
        self.httpd.shutdown();self.httpd.server_close();server.PORT=self.old;self.thread.join()
    def request(self,method,path,body=None,headers=None):
        c=http.client.HTTPConnection('127.0.0.1',self.httpd.server_port,timeout=4)
        try:
            c.request(method,path,body,headers or {});r=c.getresponse();return r.status,r.read()
        finally:c.close()
    def test_index_token(self):
        code,body=self.request('GET','/');self.assertEqual(code,200);self.assertIn(server.TOKEN.encode(),body)
        self.assertNotIn(b'__TOKEN__',body)
    def test_capture_requires_token_and_authorization(self):
        with patch.object(server,'capture') as fn:
            code,_=self.request('POST','/api/capture','{}');self.assertEqual(code,403)
            headers={'Origin':f'http://127.0.0.1:{server.PORT}','X-Webfreeze-Token':server.TOKEN,'Content-Type':'application/json'}
            code,_=self.request('POST','/api/capture','{}',headers);self.assertEqual(code,400);fn.assert_not_called()
    def test_capture_zip_contract(self):
        with patch.object(server,'capture',return_value=('<p>ok</p>',{'url':'https://example.com/','links':['/private'],'bytes':9})) as fn:
            headers={'Origin':f'http://127.0.0.1:{server.PORT}','X-Webfreeze-Token':server.TOKEN,'Content-Type':'application/json'}
            code,body=self.request('POST','/api/capture',json.dumps({'url':'https://example.com/','authorized':True,'zip':True}),headers)
            self.assertEqual(code,200);data=json.loads(body);self.assertNotIn('links',data['stats']);self.assertEqual(data['html'],'<p>ok</p>');fn.assert_called_once()
            with ZipFile(BytesIO(base64.b64decode(data['zip']))) as z:self.assertEqual(z.read('index.html'),b'<p>ok</p>')
