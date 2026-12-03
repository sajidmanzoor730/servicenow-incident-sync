/* Before-update rule: assign revision for non-integration writes. */
(function executeRule(current,previous) {
    if (gs.getUserName()===gs.getProperty('x_demo.integration_user')) return;
    if (!current.short_description.changes() && !current.state.changes()) return;
    if (!current.u_external_id) return;
    current.u_sync_revision=Number(previous.u_sync_revision)+1;
})(current,previous);