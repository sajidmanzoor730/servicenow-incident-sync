"""Durable single-worker incident synchronization reference implementation."""
import hashlib, hmac, json, os, sqlite3, time, urllib.request, urllib.error, uuid, random
from urllib.parse import urlsplit
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
MAX_ATTEMPTS = 5

def connect(path):
    db = sqlite3.connect(path, timeout=10)
    db.execute('PRAGMA journal_mode=WAL')
    db.executescript("""CREATE TABLE IF NOT EXISTS inbox(origin TEXT,event_id TEXT,digest TEXT,PRIMARY KEY(origin,event_id));
    CREATE TABLE IF NOT EXISTS incidents(id TEXT PRIMARY KEY,short_description TEXT,state TEXT,revision INTEGER);
    CREATE TABLE IF NOT EXISTS outbox(id TEXT PRIMARY KEY,destination TEXT,payload TEXT,attempts INTEGER DEFAULT 0,due REAL DEFAULT 0,status TEXT DEFAULT 'pending',error TEXT DEFAULT '');""")
    return db

def sign(secret,raw):
    return hmac.new(secret.encode(),raw,hashlib.sha256).hexdigest()

def verify(secret,raw,timestamp,signature,now=None):
    try:
        stamp=int(timestamp)
        if abs((time.time() if now is None else now)-stamp)>300: return False
        return hmac.compare_digest(signature,sign(secret,str(stamp).encode()+b'.'+raw))
    except (ValueError,TypeError): return False

def ingest(path,event,origin):
    if not isinstance(event,dict): raise ValueError('object required')
    if origin not in ('local','servicenow'): raise ValueError('invalid origin')
    for key in ('event_id','incident_id','short_description','state'):
        if not isinstance(event.get(key),str) or not event[key] or len(event[key])>500: raise ValueError('invalid '+key)
    if event['state'] not in ('new','in_progress','resolved','closed'): raise ValueError('invalid state')
    revision=event.get('revision')
    if type(revision) is not int or revision<1: raise ValueError('invalid revision')
    raw=json.dumps(event,sort_keys=True,separators=(',',':'))
    digest=hashlib.sha256(raw.encode()).hexdigest()
    with closing(connect(path)) as db,db:
        db.execute('BEGIN IMMEDIATE')
        prior=db.execute('SELECT digest FROM inbox WHERE origin=? AND event_id=?',(origin,event['event_id'])).fetchone()
        if prior:
            if prior[0]!=digest: raise ValueError('event ID reused with different payload')
            return 'duplicate'
        db.execute('INSERT INTO inbox VALUES (?,?,?)',(origin,event['event_id'],digest))
        current=db.execute('SELECT revision FROM incidents WHERE id=?',(event['incident_id'],)).fetchone()
        if current and current[0]>=revision: return 'stale'
        db.execute('INSERT INTO incidents VALUES (?,?,?,?) ON CONFLICT(id) DO UPDATE SET short_description=excluded.short_description,state=excluded.state,revision=excluded.revision',(event['incident_id'],event['short_description'],event['state'],revision))
        if origin=='local': db.execute('INSERT INTO outbox(id,destination,payload) VALUES (?,?,?)',(str(uuid.uuid4()),'servicenow',raw))
        return 'accepted'

def queue_metrics(path):
    with closing(connect(path)) as db:
        counts=dict(db.execute("SELECT status,count(*) FROM outbox GROUP BY status"))
        return {s:counts.get(s,0) for s in ("pending","delivered","dead")}

def replay(path,key):
    with closing(connect(path)) as db,db:
        return db.execute("UPDATE outbox SET status='pending',attempts=0,due=0 WHERE id=? AND status='dead'",(key,)).rowcount==1

def deliver(path,sender,now=None,jitter=0):
    now=time.time() if now is None else now
    with closing(connect(path)) as db:
        row=db.execute("SELECT id,payload,attempts FROM outbox WHERE status='pending' AND due<=? ORDER BY rowid LIMIT 1",(now,)).fetchone()
        if not row: return None
        key,payload,attempts=row; attempts+=1
        try: code=sender(payload.encode())
        except (TimeoutError,OSError): code=0
        retry=code in (0,408,429) or 500<=code<=599
        status='delivered' if 200<=code<300 else ('pending' if retry and attempts<MAX_ATTEMPTS else 'dead')
        error='' if status=='delivered' else f'http_{code}' if code else 'transport_error'
        with db: db.execute('UPDATE outbox SET attempts=?,due=?,status=?,error=? WHERE id=?',(attempts,now+min(60,2**attempts+random.uniform(0,jitter)),status,error,key))
        result={'event_id':json.loads(payload)['event_id'],'attempt':attempts,'status':status,'error':error}
        print(json.dumps(result),flush=True)
        return result

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None

def http_sender(raw):
    endpoint=os.environ['SN_ENDPOINT']
    parsed=urlsplit(endpoint)
    if parsed.scheme!='https' and not (parsed.scheme=='http' and parsed.hostname in ('127.0.0.1','localhost')):
        raise ValueError('HTTPS required except loopback demo')
    req=urllib.request.Request(endpoint,data=raw,headers={'Content-Type':'application/json','Authorization':'Bearer '+os.environ['SN_TOKEN']},method='POST')
    try:
        with urllib.request.build_opener(NoRedirect()).open(req,timeout=5) as response: return response.status
    except urllib.error.HTTPError as exc:
        with closing(exc): return exc.code

def make_server(path,secret,local,host='127.0.0.1',port=8080):
    if not secret or not local: raise ValueError('nonempty secrets required')
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(10)
        def do_GET(self):
            if self.path=='/health':
                data={"status":"ok"}
            elif self.path=='/metrics':
                if not hmac.compare_digest(self.headers.get('Authorization',''),'Bearer '+local): self.send_error(401); return
                data=queue_metrics(path)
            else: self.send_error(404); return
            self.send_response(200); self.send_header('Content-Type','application/json'); self.end_headers(); self.wfile.write(json.dumps(data).encode())
        def do_POST(self):
            try:
                n=int(self.headers.get('Content-Length','0'))
                if not 0<n<=65536: self.send_error(400); return
                raw=self.rfile.read(n)
                if self.path=='/events/local':
                    valid=hmac.compare_digest(self.headers.get('Authorization',''),'Bearer '+local); origin='local'
                elif self.path=='/webhooks/servicenow':
                    valid=verify(secret,raw,self.headers.get('X-Timestamp',''),self.headers.get('X-Signature','')); origin='servicenow'
                else: self.send_error(404); return
                if not valid: self.send_error(401); return
                result=ingest(path,json.loads(raw),origin)
                self.send_response(200 if result!='accepted' else 202); self.send_header('Content-Type','application/json'); self.end_headers(); self.wfile.write(json.dumps({'status':result}).encode())
            except (ValueError,TypeError,AttributeError): self.send_error(400)
        def log_message(self,*args): pass
    return ThreadingHTTPServer((host,port),Handler)

def serve():
    make_server(os.getenv('SYNC_DB','sync.db'),os.environ['WEBHOOK_SECRET'],os.environ['LOCAL_TOKEN'],os.getenv('BIND_HOST','127.0.0.1'),int(os.getenv('PORT','8080'))).serve_forever()

if __name__=='__main__':
    import sys
    if len(sys.argv)>1 and sys.argv[1]=='worker':
        while True:
            if deliver(os.getenv('SYNC_DB','sync.db'),http_sender,jitter=1) is None: time.sleep(1)
    elif len(sys.argv)>1 and sys.argv[1]=='replay':
        if len(sys.argv)!=4 or sys.argv[3]!='--reconciled': sys.exit('Usage: python sync.py replay OUTBOX_ID --reconciled')
        if not replay(os.getenv('SYNC_DB','sync.db'),sys.argv[2]): sys.exit('No matching dead event')
    elif len(sys.argv)>1 and sys.argv[1]=='metrics':
        print(json.dumps(queue_metrics(os.getenv('SYNC_DB','sync.db'))))
    else: serve()
