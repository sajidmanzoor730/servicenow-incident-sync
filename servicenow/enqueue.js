/* After-update rule: persist outbound payload. Configure table per setup guide. */
(function executeRule(current,previous) {
    if (gs.getUserName()===gs.getProperty('x_demo.integration_user')) return;
    if (!current.short_description.changes() && !current.state.changes()) return;
    var state={'1':'new','2':'in_progress','6':'resolved','7':'closed'}[String(current.state)];
    if (!state || !current.u_external_id) return;
    var event={event_id:gs.generateGUID(),incident_id:String(current.u_external_id),
        short_description:String(current.short_description),state:state,revision:Number(current.u_sync_revision)};
    var q=new GlideRecord('u_incident_sync_outbox');
    q.initialize(); q.u_event_id=event.event_id; q.u_payload=JSON.stringify(event);
    q.u_status='pending'; q.u_attempts=0; q.u_due=new GlideDateTime();
    if (!q.insert()) gs.error('Incident sync enqueue failed: '+event.event_id);
})(current,previous);