(function(){
var $=function(id){return document.getElementById(id)},view='login';
function msg(t,ok){$('amsg').textContent=t;$('amsg').className=ok?'ok':''}
function setView(v){
  view=v;msg('');
  document.querySelectorAll('[data-for]').forEach(function(n){n.hidden=n.dataset.for.split(' ').indexOf(v)<0});
  $('atabs').hidden=v==='reset';
  $('rtitle').hidden=$('rtext').hidden=v!=='reset';
  $('apass').value='';
  $('t-login').className=v==='login'?'on':'';$('t-signup').className=v==='signup'?'on':'';
  $('asubmit').textContent={login:'Login',signup:'Create Account',reset:'Send reset link'}[v];
}
async function enter(){
  var user=await api('/api/auth/me'),wanted=user.role;
  var recruiter=wanted==='recruiter'&&user.recruiter;
  $('whoami').textContent=user.name+' ('+(recruiter?'RECRUITER':'CANDIDATE')+')';
  $('logout').hidden=false;$('auth').hidden=true;$('app').hidden=false;
  window.ATS.start(!recruiter);
}
$('logout').onclick=async function(){await api('/api/auth/logout',{method:'POST'});location.href='/'};
$('t-login').onclick=function(){setView('login')};$('t-signup').onclick=function(){setView('signup')};
$('aforgot').onclick=function(){setView('reset')};$('aback').onclick=function(){setView('login')};
$('ashow').onclick=function(){var p=$('apass'),s=p.type==='password';p.type=s?'text':'password';this.setAttribute('aria-label',s?'Hide password':'Show password')};
$('aform').onsubmit=async function(e){
  e.preventDefault();msg('');$('asubmit').disabled=true;
  var email=$('aemail').value.trim(),password=$('apass').value;
  try{
    if(view==='reset')msg((await api('/api/auth/forgot',{method:'POST',body:{email:email}})).message,true);
    else{
      var body={email:email,password:password,role:$('arole').value};if(view==='signup')body.name=$('aname').value.trim();
      await api('/api/auth/'+view,{method:'POST',body:body});await enter();
    }
  }catch(x){msg(x.message)}
  $('asubmit').disabled=false;
};
/* older reset links pointed here: send them to the reset page */
function openReset(){
  if(location.hash.indexOf('#reset-')!==0)return false;
  location.replace('reset.html#'+location.hash.slice(7));return true;
}
window.addEventListener('hashchange',openReset);
async function google_setup(){
  var config=await api('/api/auth/config');
  if(!config.google_client_id){
    var b=document.createElement('button');b.type='button';b.className='google';b.textContent='Continue with Google';
    b.onclick=function(){msg('Google login is not set up yet. Add GOOGLE_CLIENT_ID in the .env file.')};
    $('agoogle').textContent='';$('agoogle').append(b);return;
  }
  if(!window.google){window.addEventListener('load',google_setup,{once:true});return}
  google.accounts.id.initialize({client_id:config.google_client_id,callback:async function(res){
    try{await api('/api/auth/google',{method:'POST',body:{credential:res.credential,role:$('arole').value}});await enter()}catch(x){msg(x.message)}
  }});
  google.accounts.id.renderButton($('agoogle'),{theme:'outline',size:'large',shape:'pill',text:'continue_with',width:340});
}
(async function(){
  if(openReset())return;
  setView('login');
  if(location.hash==='#changed'){
    window.history.replaceState(null,'','/');
    msg('Password changed. Log in with your new password.',true);$('auth').hidden=false;
  }else try{await enter()}catch(e){$('auth').hidden=false}
  google_setup();
})();
})();
