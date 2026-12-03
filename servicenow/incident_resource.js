/* Scripted REST POST resource template. Require authentication, role and unique external ID index. */
(function process(request,response) {
    if (!gs.hasRole('x_demo.integration')) { response.setStatus(403); return; }
    var e=request.body.data;
    if (!e || !e.incident_id || !e.event_id || !e.short_description ||
        !/^(new|in_progress|resolved|closed)$/.test(e.state) || !Number.isInteger(e.revision) || e.revision<1) {
        response.setStatus(400); return;
    }
    var gr=new GlideRecord('incident');
    var exists=gr.get('u_external_id',e.incident_id);
    if (exists && Number(gr.u_sync_revision)>=e.revision) {
        response.setStatus(200); response.setBody({status:'duplicate_or_stale'}); return;
    }
    if (!exists) gr.initialize();
    gr.u_external_id=e.incident_id;
    gr.u_sync_revision=e.revision;
    gr.short_description=e.short_description;
    gr.state={new:1,in_progress:2,resolved:6,closed:7}[e.state];
    var id=exists?gr.update():gr.insert();
    if (!id) { response.setStatus(409); return; }
    response.setStatus(exists?200:201); response.setBody({sys_id:String(id)});
})(request,response);
