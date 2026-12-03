import json, tempfile, threading, time, unittest, urllib.request, urllib.error
from pathlib import Path
from contextlib import closing
from sync import make_server, sign, verify, deliver, ingest
class HTTPTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.db=str(Path(self.tmp.name)/'http.db')
        self.server=make_server(self.db,'test-secret','test-token',port=0)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True); self.thread.start()
        self.addCleanup(self.server.server_close); self.addCleanup(self.server.shutdown)
        self.url='http://127.0.0.1:'+str(self.server.server_port)
        self.event=dict(event_id='e1',incident_id='i1',short_description='Demo',state='new',revision=1)
    def post(self,path,event,headers):
        raw=json.dumps(event).encode()
        req=urllib.request.Request(self.url+path,data=raw,headers=headers,method='POST')
        try:
            with urllib.request.urlopen(req,timeout=3) as r: return r.status
        except urllib.error.HTTPError as e:
            with closing(e): return e.code
    def test_local_auth_and_validation(self):
        self.assertEqual(self.post('/events/local',self.event,{}),401)
        headers={'Authorization':'Bearer test-token'}
        self.assertEqual(self.post('/events/local',self.event,headers),202)
        self.assertEqual(self.post('/events/local',self.event,headers),200)
        self.assertEqual(self.post('/events/local',dict(self.event,revision=-1),headers),400)
    def test_signed_reverse(self):
        event=dict(self.event,event_id='remote',revision=2)
        stamp=str(int(time.time())); raw=json.dumps(event).encode()
        headers={'X-Timestamp':stamp,'X-Signature':sign('test-secret',stamp.encode()+b'.'+raw)}
        self.assertEqual(self.post('/webhooks/servicenow',event,headers),202)
        self.assertEqual(self.post('/webhooks/servicenow',event,headers),200)
        self.assertEqual(self.post('/webhooks/servicenow',dict(event,state='resolved'),headers),401)
    def test_expired_signature(self):
        self.assertFalse(verify('test-secret',b'{}','100',sign('test-secret',b'100.{}'),401))
    def test_restart_persistence(self):
        ingest(self.db,self.event,'local')
        self.assertEqual(deliver(self.db,lambda _:503,0)['status'],'pending')
        self.assertEqual(deliver(self.db,lambda _:201,2)['attempt'],2)
