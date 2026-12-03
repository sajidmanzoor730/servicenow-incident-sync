/* Scheduled script, one dispatcher only. Validate Glide HMAC API in target scope.
   Named REST Message Incident Sync / deliver must use HTTPS and approved credentials. */
(function dispatch() {
    var q=new GlideRecord('u_incident_sync_outbox');
    q.addQuery('u_status','pending'); q.addQuery('u_due','<=',new GlideDateTime());
    q.orderBy('u_due'); q.setLimit(50); q.query();
    while(q.next()) {
        var attempt=Number(q.u_attempts)+1, status=0, raw=String(q.u_payload);
        try {
            var stamp=String(Math.floor(Number(new GlideDateTime().getNumericValue())/1000));
            // Script Include must retrieve a protected secret via the instance's approved mechanism.
            var signature=new IncidentSyncSigner().sign(stamp+'.'+raw);
            var rm=new sn_ws.RESTMessageV2('Incident Sync','deliver');
            rm.setRequestHeader('Content-Type','application/json');
            rm.setRequestHeader('X-Timestamp',stamp); rm.setRequestHeader('X-Signature',signature);
            rm.setRequestBody(raw); rm.setHttpTimeout(5000);
            status=rm.execute().getStatusCode();
        } catch(e) { status=0; }
        var success=status>=200 && status<300;
        var retry=status===0 || status===408 || status===429 || status>=500 && status<=599;
        q.u_attempts=attempt; q.u_last_status=status;
        q.u_status=success?'delivered':retry && attempt<5?'pending':'dead';
        var due=new GlideDateTime(); due.addSeconds(Math.min(60,Math.pow(2,attempt))); q.u_due=due;
        q.update();
        gs.info('Incident sync event='+q.u_event_id+' attempt='+attempt+' status='+q.u_status);
    }
})();