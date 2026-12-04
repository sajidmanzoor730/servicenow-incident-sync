import unittest,tempfile,sqlite3
from pathlib import Path
from contextlib import closing
from sync import ingest,deliver,sign,verify
class SyncTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.db=str(Path(self.tmp.name)/'test.db')
        self.e=dict(event_id='e1',incident_id='demo-1',short_description='Demo incident',state='new',revision=1)
    def test_duplicate_and_reverse_no_echo(self):
        self.assertEqual(ingest(self.db,self.e,'local'),'accepted')
        self.assertEqual(ingest(self.db,self.e,'local'),'duplicate')
        self.assertEqual(ingest(self.db,dict(self.e,event_id='e2',revision=2,state='resolved'),'servicenow'),'accepted')
        with closing(sqlite3.connect(self.db)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM outbox').fetchone()[0],1)
            self.assertEqual(db.execute('SELECT state FROM incidents').fetchone()[0],'resolved')
    def test_retry(self):
        ingest(self.db,self.e,'local')
        self.assertEqual(deliver(self.db,lambda _:503,0)['status'],'pending')
        self.assertIsNone(deliver(self.db,lambda _:200,1))
        self.assertEqual(deliver(self.db,lambda _:200,2)['status'],'delivered')
    def test_auth_dead(self):
        ingest(self.db,self.e,'local')
        self.assertEqual(deliver(self.db,lambda _:401,0)['status'],'dead')
    def test_timeout_exhaustion(self):
        ingest(self.db,self.e,'local')
        def timeout(_): raise TimeoutError()
        for i in range(5): result=deliver(self.db,timeout,i*100)
        self.assertEqual(result['status'],'dead'); self.assertEqual(result['attempt'],5)
    def test_conflict_stale_and_signature(self):
        ingest(self.db,self.e,'local')
        with self.assertRaises(ValueError): ingest(self.db,dict(self.e,state='resolved'),'local')
        self.assertEqual(ingest(self.db,dict(self.e,event_id='e2'),'servicenow'),'stale')
        self.assertNotEqual(sign('demo',b'a'),sign('demo',b'b'))

    def test_invalid_revisions_do_not_enqueue(self):
        for revision in (True, 0, -1, 1.5, '1'):
            with self.subTest(revision=revision), self.assertRaises(ValueError):
                ingest(self.db, dict(self.e, revision=revision), 'local')
        self.assertEqual(ingest(self.db,self.e,'local'),'accepted')
        with closing(sqlite3.connect(self.db)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM outbox').fetchone()[0],1)

    def test_signature_timestamp_boundary(self):
        raw=b'example'
        signature=sign('demo',b'1000.'+raw)
        self.assertTrue(verify('demo',raw,'1000',signature,now=1300))
        self.assertFalse(verify('demo',raw,'1000',signature,now=1301))
        self.assertFalse(verify('demo',raw,'1000',signature,now=699))
