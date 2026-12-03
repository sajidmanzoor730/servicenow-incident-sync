import tempfile
from pathlib import Path
from sync import ingest,deliver
with tempfile.TemporaryDirectory() as tmp:
    db=str(Path(tmp)/'demo.db')
    e=dict(event_id='demo-event-1',incident_id='demo-incident-1',short_description='Example login issue',state='new',revision=1)
    print('local:',ingest(db,e,'local'))
    deliver(db,lambda _:503,0)
    deliver(db,lambda _:201,2)
    print('inbound:',ingest(db,dict(e,event_id='demo-event-2',state='resolved',revision=2),'servicenow'))
    print('duplicate:',ingest(db,dict(e,event_id='demo-event-2',state='resolved',revision=2),'servicenow'))
    closed=dict(e,event_id='demo-event-3',state='closed',revision=3)
    print('closure:',ingest(db,closed,'servicenow'))
    print('closure duplicate:',ingest(db,closed,'servicenow'))
    import sqlite3
    from contextlib import closing
    with closing(sqlite3.connect(db)) as conn:
        print('final state:',conn.execute('SELECT state FROM incidents').fetchone()[0])
