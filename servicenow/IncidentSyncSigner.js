/* Script Include: global-scope example. Verify API availability and secret storage
   on the authorized instance before deployment. Property must be encrypted and ACL restricted. */
var IncidentSyncSigner=Class.create();
IncidentSyncSigner.prototype={
    initialize:function(){},
    sign:function(message){
        var secret=gs.getProperty('x_demo.webhook_secret','');
        if (!secret) throw new Error('Webhook secret not configured');
        var key=GlideStringUtil.base64Encode(secret);
        var encoded=new GlideCertificateEncryption().generateMac(key,'HmacSHA256',message);
        // generateMac returns base64; convert decoded bytes to lowercase hex.
        var bytes=GlideStringUtil.base64DecodeAsBytes(encoded),hex='';
        for(var i=0;i<bytes.length;i++) hex+=('0'+(bytes[i]&255).toString(16)).slice(-2);
        return hex;
    },
    type:'IncidentSyncSigner'
};