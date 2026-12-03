import json, os, sqlite3, tempfile, threading, time, unittest, urllib.request
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from sync import make_server, ingest, deliver, http_sender, sign, queue_metrics, replay

class RoundTrip(unittest.TestCase):
    def test_network_roundtrip_and_recovery(self):
        with tempfile.TemporaryDirectory() as temp:
            db=str(Path(temp)/'local.db')
            accepted=[]
            class Remote(BaseHTTPRequestHandler):
                def do_POST(self):
                    raw=self.rfile.read(int(self.headers['Content-Length']))
                    event=json.loads(raw)
                    if not accepted:
                        accepted.append(event)
                        self.send_response(503)
                    else:
                        if event != accepted[0]: self.send_response(409)
                        else: self.send_response(200)
                    self.end_headers()
                def log_message(self,*args): pass
            remote=ThreadingHTTPServer(('127.0.0.1',0),Remote)
            local=make_server(db,'test-secret','test-token',port=0)
            for server in (remote,local):
                threading.Thread(target=server.serve_forever,daemon=True).start()
            try:
                event=dict(event_id='e1',incident_id='i1',short_description='Demo',state='new',revision=1)
                self.assertEqual(ingest(db,event,'local'),'accepted')
                with patch.dict(os.environ,{'SN_ENDPOINT':f'http://127.0.0.1:{remote.server_port}/incident','SN_TOKEN':'test-token'}):
                    self.assertEqual(deliver(db,http_sender,0)['status'],'pending')
                    self.assertEqual(deliver(db,http_sender,2)['status'],'delivered')
                update=dict(event,event_id='e2',state='resolved',revision=2)
                raw=json.dumps(update).encode(); stamp=str(int(time.time()))
                req=urllib.request.Request(f'http://127.0.0.1:{local.server_port}/webhooks/servicenow',data=raw,headers={'X-Timestamp':stamp,'X-Signature':sign('test-secret',stamp.encode()+b'.'+raw)},method='POST')
                with urllib.request.urlopen(req,timeout=3) as response: self.assertEqual(response.status,202)
                with closing(sqlite3.connect(db)) as conn:
                    self.assertEqual(conn.execute('SELECT state FROM incidents').fetchone()[0],'resolved')
                closed=dict(update,event_id='e3',state='closed',revision=3)
                raw=json.dumps(closed).encode(); stamp=str(int(time.time()))
                headers={'X-Timestamp':stamp,'X-Signature':sign('test-secret',stamp.encode()+b'.'+raw)}
                for expected in (202,200):
                    req=urllib.request.Request(f'http://127.0.0.1:{local.server_port}/webhooks/servicenow',data=raw,headers=headers,method='POST')
                    with urllib.request.urlopen(req,timeout=3) as response: self.assertEqual(response.status,expected)
                with closing(sqlite3.connect(db)) as conn:
                    self.assertEqual(conn.execute('SELECT state,revision FROM incidents').fetchone(),('closed',3))
                self.assertEqual(queue_metrics(db),{'pending':0,'delivered':1,'dead':0})
            finally:
                for server in (remote,local): server.shutdown(); server.server_close()

    def test_replay_requires_dead_item_and_preserves_id(self):
        with tempfile.TemporaryDirectory() as temp:
            db=str(Path(temp)/'local.db')
            event=dict(event_id='e1',incident_id='i1',short_description='Demo',state='new',revision=1)
            ingest(db,event,'local')
            deliver(db,lambda _:401,0)
            with closing(sqlite3.connect(db)) as conn: key=conn.execute('SELECT id FROM outbox').fetchone()[0]
            self.assertTrue(replay(db,key))
            self.assertFalse(replay(db,key))
            self.assertEqual(deliver(db,lambda raw: 200 if json.loads(raw)==event else 400,0)['status'],'delivered')
