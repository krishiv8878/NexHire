(function(){
var $=function(id){return document.getElementById(id)};
var token=location.hash.slice(1);
function msg(t){$('amsg').textContent=t}
function show(on){document.querySelectorAll('.field,#save').forEach(function(n){n.hidden=!on})}
function expired(){
  show(false);msg('');$('title').textContent='Link expired';
  $('help').textContent='This reset link has expired or was already used. To get a new one, go to login and choose Forgot password.';
}
async function post(path,body){
  var res=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json','x-requested-with':'krishiv'},body:JSON.stringify(body)});
  var data=await res.json();
  if(!res.ok)throw new Error(typeof data.detail==='string'?data.detail:'Please check your password and try again.');
  return data;
}
$('rform').onsubmit=async function(e){
  e.preventDefault();msg('');
  var password=$('new1').value;
  if(password.length<8)return msg('Use at least 8 characters.');
  if(password!==$('new2').value)return msg('The two passwords do not match.');
  $('save').disabled=true;
  try{
    await post('/api/auth/reset',{token:token,password:password});
    location.replace('/#changed');
  }catch(x){
    if(x.message.indexOf('no longer valid')>=0)expired();else msg(x.message);
    $('save').disabled=false;
  }
};
window.addEventListener('hashchange',function(){location.reload()});
window.addEventListener('pageshow',function(e){if(e.persisted)location.reload()});
show(false);
(async function(){
  try{
    if(token&&(await post('/api/auth/reset-check',{token:token})).valid)show(true);else expired();
  }catch(x){msg(x.message)}
})();
})();
