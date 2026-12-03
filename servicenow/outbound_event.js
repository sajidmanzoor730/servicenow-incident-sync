/* After-update Business Rule template. Configure durable asynchronous event handler. */
(function executeRule(current,previous) {
    if (gs.getUserName()===gs.getProperty('x_demo.integration_user')) return;
    if (!current.short_description.changes() && !current.state.changes()) return;
    var state={'1':'new','2':'in_progress','6':'resolved'}[String(current.state)];
    if (!state || !current.u_external_id) return;
    var event={event_id:gs.generateGUID(),incident_id:String(current.u_external_id),
        short_description:String(current.short_description),state:state,
        revision:Number(current.u_sync_revision)+1};
    // Handler must persist payload, atomically allocate revision, sign exact bytes,
    // and retry transient failures using the same event ID.
    gs.eventQueue('x_demo.incident.sync',current,JSON.stringify(event),'');
})(current,previous);
