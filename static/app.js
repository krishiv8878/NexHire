(function(){
var $=function(id){return document.getElementById(id)};
var batch=[],history=[],current=null,mine=true,busy=false,picked=[],saved=[];

/* ---------- small helpers ---------- */
function el(tag,attrs,kids){
  var n=document.createElement(tag);
  for(var k in attrs||{}){if(k.indexOf('on')===0)n[k]=attrs[k];else n.setAttribute(k,attrs[k])}
  [].concat(kids==null?[]:kids).forEach(function(c){n.append(c)});return n;
}
function btn(text,fn,cls){return el('button',{type:'button',class:cls||'',onclick:fn},text)}
function badge(text,cls){return el('span',{class:'badge '+cls},text)}
function names(list){return list.map(function(k){return k.name})}
function say(msg){$('err').textContent=msg}
function threshold(){return +$('threshold').value}
function level(score){
  var t=threshold(),pass=score>=t,mid=score>=t-20;
  return {key:pass?'Strong':mid?'Medium':'Weak',status:pass?'PASS':'REJECT',fit:pass?'Strong Fit':mid?'Medium Fit':'Weak Fit',cls:pass?'good':mid?'warn':'bad'};
}
function span(m){var y=Math.floor(m/12),r=m%12;return [y?y+(y===1?' year':' years'):'',r?r+(r===1?' month':' months'):''].filter(Boolean).join(' ')||'under a month'}
function confirmBtn(text,fn){
  var b=btn(text,function(){if(b.textContent!=='Confirm?'){b.textContent='Confirm?';return}fn()},'text danger');
  b.onblur=function(){b.textContent=text};return b;
}
function copyBtn(text,getText){
  var b=btn(text,function(){
    var fail=function(){b.textContent='Copy is blocked'};
    try{navigator.clipboard.writeText(getText()).then(function(){b.textContent='Copied'},fail)}catch(e){fail()}
  },'soft');
  return b;
}

/* ---------- downloads ---------- */
function save(filename,data){
  var a=el('a',{href:URL.createObjectURL(data instanceof Blob?data:new Blob([data])),download:filename});
  document.body.append(a);a.click();a.remove();
}
function xml(s){return String(s).replace(/[\x00-\x08\x0B\x0C\x0E-\x1F]/g,'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;')}
async function docx(text){
  var z=new JSZip();
  z.file('[Content_Types].xml','<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>');
  z.file('_rels/.rels','<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>');
  z.file('word/document.xml','<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'+text.split('\n').map(function(l){return '<w:p><w:r><w:t xml:space="preserve">'+xml(l)+'</w:t></w:r></w:p>'}).join('')+'</w:body></w:document>');
  return z.generateAsync({type:'blob'});
}
var HEAD=['Candidate','Target role','Work experience','Score %','Status','Matched skills','Missing skills','File','Date'];
function record(it){return {name:it.name,role:it.role,exp:it.exp,score:it.r.kw,status:level(it.r.kw).status,matched:names(it.r.matched).join(', '),missing:names(it.r.missing).join(', '),file:it.file,date:new Date().toLocaleDateString('en-GB')}}
function cells(h){return [h.name,h.role,h.exp,h.score,h.status,h.matched,h.missing,h.file,h.date]}
function safe(v){v=String(v);return /^[=+\-@\t\r]/.test(v)?"'"+v:v}
async function exportList(list,format,base){
  if(!list.length){say('There is nothing to download yet.');return}
  var rows=[HEAD].concat(list.map(function(h){return cells(h).map(function(v){return typeof v==='number'?v:safe(v)})}));
  try{
    if(format==='csv')return save(base+'.csv','\ufeff'+rows.map(function(r){return r.map(function(v){return '"'+String(v).replace(/"/g,'""')+'"'}).join(',')}).join('\r\n'));
    if(format==='xlsx'){var wb=XLSX.utils.book_new();XLSX.utils.book_append_sheet(wb,XLSX.utils.aoa_to_sheet(rows),'Screening');return save(base+'.xlsx',XLSX.write(wb,{type:'array',bookType:'xlsx'}))}
    var text='KRISHIV ATS CHECKER - SCREENING REPORT\n\n'+list.map(function(h){return HEAD.map(function(k,i){return k+': '+cells(h)[i]}).join('\n')}).join('\n\n');
    if(format==='txt')return save(base+'.txt',text);
    return save(base+'.docx',await docx(text));
  }catch(e){say('That format could not be created. Try CSV or TXT.')}
}
function downloadRow(list,base){
  return el('div',{class:'row tools'},[el('span',{class:'sub'},'Download report:')].concat([['CSV','csv'],['Excel','xlsx'],['Text','txt'],['Word','docx']].map(function(f){return btn(f[0],function(){exportList(list(),f[1],base)})})));
}

/* ---------- where each skill was found ---------- */
function evidence(it){
  var list=it.r.matched.filter(function(k){return k.line});
  if(!list.length)return el('div');
  return el('details',{class:'viewer evidence'},[el('summary',{},'Where each matched skill was found ('+list.length+')')].concat(list.map(function(k){
    var other=k.skill&&k.found!==k.name;
    return el('div',{class:'proof'},[el('b',{},label(k.name)),other?el('span',{class:'sub'},' written as "'+k.found+'"'):'',el('p',{},k.line)]);
  })));
}

/* ---------- screening result ---------- */
function gaps(it){
  var pref=[],rest=[],on=false;
  clean(it.jd).toLowerCase().split('\n').forEach(function(l){
    if(!l){on=false;return}
    if(/^.{0,40}(preferred|nice to have|good to have|optional|bonus)/.test(l))on=true;else if(/^.{0,30}(required|mandatory|must have|responsibilities)/.test(l))on=false;
    (on||/preferred|nice to have|good to have|is a plus/.test(l)?pref:rest).push(l);
  });
  var P=pref.join(' '),R=rest.join(' '),out={must:[],pref:[]};
  it.r.missing.forEach(function(k){var forms=k.skill?k.forms:[k.name];out[count(P,forms)&&!count(R,forms)?'pref':'must'].push(k.name)});
  return out;
}
var UPPER={adf:'ADF','azure data factory':'Azure Data Factory',ssis:'SSIS',ssrs:'SSRS','sql server':'SQL Server',aks:'AKS',waf:'WAF',sql:'SQL',aws:'AWS',gcp:'GCP','ci/cd':'CI/CD',nsg:'NSG',rbac:'RBAC',dns:'DNS',vpn:'VPN',itil:'ITIL',sla:'SLA',etl:'ETL',devops:'DevOps','azure devops':'Azure DevOps',postgresql:'PostgreSQL',appsec:'AppSec'};
function label(n){return UPPER[n]||n.replace(/\b[a-z]/g,function(c){return c.toUpperCase()})}
function summary(it){
  var l=level(it.r.kw),g=gaps(it),w=it.work;
  var total=w.total?span(w.total)+' (from the job dates).'+(w.stated?' Resume states '+w.stated+' years.':''):w.stated?w.stated+' years (stated in the resume; no job dates found).':'no job dates found.';
  var box=el('div',{class:'summary'},[el('h4',{},'RECRUITER SUMMARY'),
    el('p',{},'Result: '+(l.status==='PASS'?'PASSED':'REJECTED')+' ('+it.r.kw+'% against a '+threshold()+'% threshold).'),
    el('p',{},'Total experience: '+total),
    el('p',{},'Mandatory gaps: '+(g.must.map(label).join(', ')||'none')),
    el('p',{},'Preferred gaps: '+(g.pref.map(label).join(', ')||'none'))]);
  if(w.jobs.length)box.append(el('h5',{},'Work history'),el('ul',{},w.jobs.map(function(j){return el('li',{},j.name+' · '+j.period+' · '+span(j.to-j.from))})));
  return box;
}
function chips(list,cls){return list.length?el('div',{class:'chips '+cls},list.map(function(k){return el('span',{},k.name)})):el('p',{class:'sub'},'none')}
function viewer(it){
  var box=el('div'),done=false,d=el('details',{class:'viewer'},[el('summary',{},'View uploaded resume'),box]);
  d.ontoggle=async function(){
    if(!d.open||done)return;done=true;
    if(/\.pdf$/i.test(it.file)&&window.pdfjsLib){
      try{var doc=await pdfjsLib.getDocument({data:await it.src.arrayBuffer()}).promise;
        for(var p=1;p<=doc.numPages;p++){var page=await doc.getPage(p),v=page.getViewport({scale:1.3}),c=el('canvas');c.width=v.width;c.height=v.height;box.append(c);await page.render({canvasContext:c.getContext('2d'),viewport:v}).promise}
        return;
      }catch(e){box.textContent=''}
    }
    box.append(el('pre',{},it.r.text));
  };
  return d;
}
function drawResult(){
  var side=$('result'),it=current;side.textContent='';
  var head=el('div',{class:'between'},el('h2',{},'2. Screening Result'));side.append(head);
  if(!it){side.append(el('p',{class:'empty'},'Upload a resume and job description to view match score, skills breakdown, and Pass/Reject status.'));return}
  var at=batch.indexOf(it),l=level(it.r.kw);
  if(batch.length>1){
    var prev=btn('← Prev',function(){open(batch[at-1])}),next=btn('Next →',function(){open(batch[at+1])},'primary');
    prev.disabled=at<=0;next.disabled=at>=batch.length-1;
    head.append(el('div',{class:'row'},[el('span',{class:'sub'},(at+1)+' / '+batch.length),prev,next]));
    var pills=el('div',{class:'pills'},batch.map(function(b,i){return btn((i+1)+'. '+b.name+' ('+b.r.kw+'%)',function(){open(b)},b===it?'on':'')}));
    side.append(pills);
  }
  var bar=el('i',{class:l.cls});bar.style.width=it.r.kw+'%';
  side.append(
    el('div',{class:'person'},[el('div',{},[el('h3',{},it.name),el('p',{class:'role'},'Role: '+it.role),el('p',{class:'file'},'File: '+it.file)]),el('div',{class:'badges'},[badge(l.status,l.cls==='good'?'good big':'bad big'),badge(l.fit,l.cls)])]),
    el('div',{class:'between'},[el('span',{},'Skills & Role Match Score'),el('span',{},it.r.kw+'% (Threshold: '+threshold()+'%)')]),
    el('div',{class:'bar'},bar),
    el('p',{class:'label good'},'MATCHED SKILLS'),chips(it.r.matched,'good'),
    evidence(it),
    el('p',{class:'label bad'},'MISSING SKILLS'),chips(it.r.missing,'bad'),
    summary(it),
    el('p',{class:'hint'},'Pass or reject comes from keyword matching only. Read the resume before deciding.'),
    downloadRow(function(){return [record(it)]},'krishiv-screening-report'),
    viewer(it));
  var active=side.querySelector('.pills .on');if(active)active.parentNode.scrollLeft=active.offsetLeft-active.parentNode.offsetLeft;
}

/* ---------- interview questions ---------- */
var SOFT=['communication','leadership','teamwork','problem solving','time management','critical thinking','collaboration','presentation','mentoring'];
var TECH={Easy:['What is {s}, and where have you used it most recently?','Explain the main parts of {s} in simple words.','When would you choose {s} for a project, and when not?'],
  Medium:['Describe how you set up or applied {s} in a real project. What did you decide and why?','A problem appears in production and {s} is involved. How do you find the cause?','How do you monitor, secure and maintain {s}?'],
  Hard:['Design a solution using {s} for a large, business-critical workload. How do you handle failure, security and cost?','What are the limits of {s}? How would you work around one of them?','You inherit a poorly set up {s} environment that is live. What do you check first, and how do you improve it without downtime?']};
var PEOPLE={Easy:'Give an example that shows your {s}.',Medium:'Tell me about a time {s} changed the result of your work.',Hard:'Describe a time your {s} was tested under pressure. What would you do differently?'};
var ASPECTS={
  Easy:['What problem does {s} solve?','Name the parts of {s} you have worked with yourself.','What did you find hardest when you first learned {s}?','Which everyday task do you do with {s}?','What mistakes do beginners make with {s}?','How do you check that {s} is working correctly?','Which tools do you use together with {s}?','How would you explain {s} to a manager who is not technical?','What would you use if {s} were not available?','Where do you look when you need help with {s}?'],
  Medium:['Tell me about a fault you fixed in {s}. How did you find it?','How do you control access to {s}?','How do you back up and restore anything that depends on {s}?','How do you roll out a change to {s} safely?','Which alerts would you set for {s}, and why?','How do you document {s} so that another person can run it?','How do you keep the cost of {s} under control?','How do you test a change to {s} before production?','Which parts of {s} have you automated?','What performance problem have you seen with {s}?'],
  Hard:['{s} fails in production at night. Walk me through the first hour.','How would you make {s} highly available, and what does that cost you?','How would you plan disaster recovery for {s}?','Security asks you to prove {s} is safe. What evidence do you show?','Usage of {s} grows ten times. What breaks first?','How would you move an existing system to {s} with little downtime?','Which design decision about {s} did you later regret, and why?','How would you set team standards for {s}?','How do you decide between {s} and an alternative for a large client?','What would you check in a review of another team\'s {s} design?']};
var PAIRS={Easy:'How do {a} and {b} differ in what they are used for?',Medium:'Describe how {a} and {b} can work together in one project.',Hard:'A problem could come from either {a} or {b}. How do you work out which one, and fix it?'};
function questions(it,lvl){
  var keys=it.r.matched.concat(it.r.missing).sort(function(a,b){return b.weight-a.weight||(a.name<b.name?-1:1)});
  var tech=keys.filter(function(k){return SOFT.indexOf(k.name)<0});
  var out=[{tag:'Role knowledge',q:{Easy:'What are the core responsibilities of a '+it.role+'?',Medium:'Which project of yours is closest to the work of a '+it.role+', and what was your part?',Hard:'What would you do in your first 90 days as a '+it.role+', and what risks would you look for?'}[lvl]}];
  function add(k,text){out.push({tag:k.name,q:text,missing:it.r.missing.indexOf(k)>=0})}
  [0,1,2].forEach(function(i){keys.forEach(function(k){
    var t=SOFT.indexOf(k.name)>=0?(i===0?PEOPLE[lvl]:''):TECH[lvl][i];
    if(t)add(k,t.split('{s}').join(k.name));
  })});
  ASPECTS[lvl].forEach(function(t){tech.forEach(function(k){add(k,t.split('{s}').join(k.name))})});
  for(var gap=1;gap<tech.length;gap++)for(var i=0;i+gap<tech.length;i++)add(tech[i],PAIRS[lvl].replace('{a}',tech[i].name).replace('{b}',tech[i+gap].name));
  return out;
}
/* question number n: after the last new one, earlier ones come back as follow-ups, so the list never ends */
function questionAt(all,n){
  var q=all[n%all.length],round=Math.floor(n/all.length);
  return round?{tag:q.tag,missing:q.missing,q:'Follow-up '+round+', using a different example from before: '+q.q}:q;
}
function drawQuestions(){
  var box=$('questions');box.textContent='';var it=current;if(!it)return;
  var lvl='Easy',shown=8,card=el('section',{class:'card'});box.append(card);
  function draw(){
    var all=questions(it,lvl),list=[];for(var n=0;n<shown;n++)list.push(questionAt(all,n));card.textContent='';
    var seg=el('div',{class:'seg'},['Easy','Medium','Hard'].map(function(n){return btn(n,function(){lvl=n;shown=8;draw()},n===lvl?'on':'')}));
    card.append(el('div',{class:'between qhead'},[el('div',{},[el('h2',{},'Tailored Interview Questions'),el('p',{class:'sub'},'For '+it.name+' ('+it.role+') · Easy → Medium → Hard based on resume & job description')]),
      el('div',{class:'row'},[seg,copyBtn('Copy Questions',function(){return list.map(function(q,i){return (i+1)+'. ['+q.tag+'] '+q.q}).join('\n')})])]));
    list.forEach(function(q,i){
      card.append(el('div',{class:'q'},[el('div',{class:'row'},[badge(lvl,lvl==='Easy'?'good':lvl==='Medium'?'warn':'bad'),badge(q.tag,'topic')]),el('p',{},(i+1)+'. '+q.q),
        el('p',{class:'why'},[el('b',{},'Why ask this? '),q.missing?'Asked in the job but not found in the resume.':'Assesses practical readiness.'])]));
    });
    var more=el('div',{class:'row'});
    if(shown>8)more.append(btn('Less Questions (-8)',function(){shown-=8;draw()}));
    more.append(btn('More Questions (+8)',function(){shown+=8;draw()},'primary'));
    card.append(el('div',{class:'between'},[el('span',{class:'sub'},'Showing '+shown+' questions'),more]));
  }
  draw();
}

/* ---------- bulk board ---------- */
function drawBoard(){
  var box=$('board');box.textContent='';if(batch.length<2)return;
  var t=threshold(),low=Math.max(0,t-20);
  var groups=[['Strong','good'],['Medium','warn'],['Weak','bad']].map(function(g){return {n:g[0],cls:g[1],list:batch.filter(function(it){return level(it.r.kw).key===g[0]})}});
  box.append(el('section',{class:'card'},[
    el('div',{class:'between'},[el('div',{},[el('h2',{},'Bulk Screening Breakdown (Strong / Medium / Weak)'),el('p',{class:'sub'},'Strong: >= '+t+'% · Medium: '+low+'%–'+(t-1)+'% · Weak: < '+low+'% (Click any card to view it)')]),
      el('div',{class:'row'},groups.map(function(g){return badge(g.n+': '+g.list.length,g.cls)}))]),
    el('div',{class:'board'},groups.map(function(g){
      return el('div',{class:'col '+g.cls},[el('h3',{},g.n+' Candidates')].concat(g.list.length?g.list.map(function(it){
        return el('button',{type:'button',class:'cand',onclick:function(){open(it);$('result').scrollIntoView({behavior:'smooth'})}},[
          el('span',{class:'top-line'},[el('span',{},it.name),el('span',{class:'pct'},it.r.kw+'%')]),
          el('span',{class:'sub cut'},it.role+' · '+it.exp),
          el('span',{class:'g cut'},[el('b',{},'Matched: '),names(it.r.matched).join(', ')||'none']),
          el('span',{class:'b cut'},[el('b',{},'Missing: '),names(it.r.missing).join(', ')||'none'])]);
      }):[el('p',{class:'none'},'No '+g.n.toLowerCase()+' candidates')]));
    })),
    downloadRow(function(){return batch.map(record)},'krishiv-bulk-report')]));
}

/* ---------- history ---------- */
async function refreshHistory(){
  try{history=await api('/api/scans'+(mine?'?mine=true':''));drawRows()}catch(e){say(e.message)}
}
async function removeScans(ids){
  for(var i=0;i<ids.length;i++){try{await api('/api/scans/'+ids[i],{method:'DELETE'})}catch(e){if(e.status!==404){say(e.message);break}}}
  await refreshHistory();
}
function passed(h){return h.status==='PASS'}
function inGroup(h,g){return g==='all'||(g==='PASS')===passed(h)}
function options(list){return list.map(function(o){return el('option',{value:o[0]},o[1])})}
var drawRows=function(){};
function buildHistory(){
  var q=el('input',{type:'text',id:'search','aria-label':'Search candidates',placeholder:'Search by candidate name or target role...'});
  var filter=el('select',{id:'filter','aria-label':'Show'},options([['all','All Candidates'],['PASS','Passed'],['REJECT','Rejected']]));
  var holder=el('div'),mailBox=el('div');
  var roles=el('select',{id:'frole'}),min=el('input',{type:'number',id:'fmin',min:'0',max:'100',placeholder:'Any'}),from=el('input',{type:'date',id:'ffrom'}),to=el('input',{type:'date',id:'fto'});
  function visible(){
    var s=q.value.toLowerCase().trim();
    return history.filter(function(h){
      return inGroup(h,filter.value)&&(h.name+' '+h.role).toLowerCase().indexOf(s)>=0&&(!roles.value||h.role===roles.value)
        &&(min.value===''||h.score>=+min.value)&&(!from.value||h.day>=from.value)&&(!to.value||h.day<=to.value);
    });
  }
  function fillRoles(){
    var keep=roles.value,list=history.map(function(h){return h.role}).filter(function(r,i,a){return r&&a.indexOf(r)===i}).sort();
    roles.textContent='';roles.append.apply(roles,options([['','All job roles']].concat(list.map(function(r){return [r,r]}))));
    roles.value=list.indexOf(keep)>=0?keep:'';
  }
  function field(text,input){return el('label',{},[text,input])}
  var clearF=btn('Clear filters',function(){q.value=roles.value=min.value=from.value=to.value='';filter.value='all';drawRows()},'soft');
  var mail=btn('Email Selected (0)',function(){writeMail()},'primary');mail.id='mail';
  function count_(){picked=picked.filter(function(id){return history.some(function(h){return h.id===id})});mail.textContent='Email Selected ('+picked.length+')';mail.disabled=!picked.length;mail.hidden=mine}
  function writeMail(){
    var chosen=history.filter(function(h){return picked.indexOf(h.id)>=0});
    if(chosen.length>25){say('Select 25 candidates or fewer at a time.');return}
    say('');mailBox.textContent='';
    var seen={},rows=chosen.map(function(h){
      var tick=el('input',{type:'checkbox','aria-label':'Send to '+h.name}),addr=el('input',{type:'email','aria-label':'Email of '+h.name,placeholder:'Email address not found in resume'});
      addr.value=h.email;tick.checked=!h.emailed&&!seen[h.email.toLowerCase()];
      var repeat=!!seen[h.email.toLowerCase()];if(h.email)seen[h.email.toLowerCase()]=true;
      return {h:h,tick:tick,addr:addr,node:el('div',{class:'to'},[tick,el('span',{},[el('b',{},h.name),el('span',{class:'sub'},' '+h.score+'%'+(h.status==='PASS'?'':' · below threshold')+(h.emailed?' · already emailed':'')+(repeat?' · same email as above':''))]),addr])};
    });
    var subject=el('input',{type:'text',id:'msubject'}),body=el('textarea',{id:'mbody'}),note=el('p',{class:'sub',id:'mnote'}),preview=el('pre');
    subject.value='You have been shortlisted for {role}';
    body.value='Dear {name},\n\nThank you for applying for {role}. We are pleased to tell you that you have been shortlisted.\n\nPlease reply to this email with the days and times you are free for an interview.\n\nKind regards,\nHiring Team';
    function show(){var h=chosen[0];preview.textContent=('Subject: '+subject.value+'\n\n'+body.value).split('{name}').join(h.name).split('{role}').join(h.role||'the role')}
    subject.oninput=body.oninput=show;show();
    var armed=false,send=btn('Send emails',async function(){
      var list=rows.filter(function(r){return r.tick.checked});
      if(!list.length){note.textContent='Tick at least one candidate.';return}
      if(list.some(function(r){return !r.addr.value.trim()||!r.addr.checkValidity()})){note.textContent='Enter a valid email address for every ticked candidate.';return}
      if(!armed){armed=true;send.textContent='Confirm: send '+list.length+(list.length===1?' email':' emails');return}
      send.disabled=true;note.textContent='Sending…';
      try{
        var r=await api('/api/shortlist',{method:'POST',body:{recipients:list.map(function(x){return {scan_id:x.h.id,email:x.addr.value.trim()}}),subject:subject.value,message:body.value}});
        note.textContent='Sent: '+r.sent.length+'.'+(r.failed.length?' Not sent: '+r.failed.join(', ')+'.':'');
        picked=picked.filter(function(id){return r.sent.indexOf(id)<0});
        rows.forEach(function(x){if(r.sent.indexOf(x.h.id)>=0)x.tick.checked=false});
        await refreshHistory();
      }catch(e){note.textContent=e.message}
      armed=false;send.disabled=false;send.textContent='Send emails';
    },'primary');
    rows.forEach(function(r){r.tick.onchange=function(){armed=false;send.textContent='Send emails'}});
    mailBox.append(el('div',{class:'mailbox'},[el('h3',{},'Review shortlist email'),el('p',{class:'sub'},'Nothing is sent until you press Send and confirm. {name} and {role} are filled in for each person.')]
      .concat(rows.map(function(r){return r.node}),[field('Subject',subject),field('Message',body),el('p',{class:'label'},'PREVIEW (first candidate)'),preview,
      el('div',{class:'row'},[send,btn('Close',function(){mailBox.textContent=''})]),note])));
    mailBox.scrollIntoView({behavior:'smooth'});
  }
  var group=el('select',{id:'group','aria-label':'Candidate group'},options([['current','All Unique (Current Filter)'],['PASS','Passed only'],['REJECT','Rejected only']]));
  var panel=el('div',{class:'menu-panel',id:'menu'},[el('p',{class:'sub'},'Candidate Group (Unique Only)'),group,el('p',{class:'label'},'CHOOSE FILE FORMAT')].concat([['CSV Spreadsheet (.csv)','csv'],['Excel Workbook (.xlsx)','xlsx'],['Notepad Text (.txt)','txt'],['Word Document (.docx)','docx']].map(function(f){
    return btn(f[0],function(){
      var g=group.value,seen={},list=(g==='current'?visible():history.filter(function(h){return inGroup(h,g)})).filter(function(h){var k=(h.name+'|'+h.role).toLowerCase();if(seen[k])return false;return seen[k]=true});
      panel.hidden=true;exportList(list,f[1],'krishiv-unique-candidates');
    });
  })));
  panel.hidden=true;
  var menu=el('div',{class:'menu'},[btn('Download Unique ▾',function(){panel.hidden=!panel.hidden},'primary'),panel]);
  // close the menu when anything else is used, so it never overlaps another control
  document.addEventListener('pointerdown',function(e){if(!menu.contains(e.target))panel.hidden=true});
  document.addEventListener('focusin',function(e){if(!menu.contains(e.target))panel.hidden=true});
  document.addEventListener('keydown',function(e){if(e.key==='Escape')panel.hidden=true});
  drawRows=function(){
    fillRoles();count_();holder.textContent='';var list=visible();
    if(!list.length){holder.append(el('p',{class:'empty'},history.length?'No candidate matches this search.':'Screened candidates will be listed here.'));return}
    holder.append(el('div',{class:'scroll'},el('table',{},[el('thead',{},el('tr',{},(mine?[]:['Select']).concat(['Candidate','Target Role','Work Experience','Score','Status','Matched Skills','Missing Skills','Date','Action']).map(function(h){return el('th',{},h)}))),
      el('tbody',{},list.map(function(h){
        var tick=el('input',{type:'checkbox','aria-label':'Select '+h.name});tick.checked=picked.indexOf(h.id)>=0;
        tick.onchange=function(){if(tick.checked)picked.push(h.id);else picked=picked.filter(function(id){return id!==h.id});mailBox.textContent='';count_()};
        return el('tr',{},(mine?[]:[el('td',{class:'pick'},tick)]).concat([el('td',{},[el('b',{},h.name),h.emailed?el('div',{class:'sub'},'Emailed'):'']),el('td',{},h.role),el('td',{},h.exp),el('td',{},el('b',{},h.score+'%')),el('td',{},badge(h.status,passed(h)?'good':'bad')),
          el('td',{class:'skills g',title:h.matched},h.matched||'none'),el('td',{class:'skills b',title:h.missing},h.missing||'none'),el('td',{class:'sub'},h.date),el('td',{},confirmBtn('Delete',function(){removeScans([h.id])}))]));
      }))])));
  };
  [q,min,from,to].forEach(function(n){n.oninput=function(){drawRows()}});filter.onchange=roles.onchange=function(){drawRows()};
  $('history').append(el('section',{class:'card'},[
    el('div',{class:'between'},[el('h2',{},'Previous Screened Candidates'),el('div',{class:'row'},[btn('Refresh',refreshHistory,'soft'),mail,menu,confirmBtn('Delete History',function(){removeScans(history.map(function(h){return h.id}))})])]),
    el('div',{class:'search'},[q,filter]),
    el('div',{class:'filters'},[field('Job role',roles),field('Minimum score',min),field('From date',from),field('To date',to),clearF]),holder,mailBox]));
  drawRows();
}

/* ---------- scores ---------- */
function drawScores(){
  var old=$('scores');if(old)old.remove();
  var it=current;if(!it)return;var r=it.r;
  function tone(v){return v>=75?'good':v>=50?'warn':'bad'}
  function big(title,v){return el('div',{},[el('h3',{},title),el('div',{class:'score '+tone(v)},[String(v),el('small',{},' /100')])])}
  var rows=r.checks.slice(1).map(function(c){
    var i=el('i',{class:tone(100*c.pts/c.max)});i.style.width=(100*c.pts/c.max)+'%';
    return el('div',{class:'check'},[el('div',{class:'between'},[el('b',{},c.name),el('b',{},Math.round(c.pts)+'/'+c.max)]),el('div',{class:'bar'},i),el('p',{class:'sub'},c.note)]);
  });
  var box=el('div',{id:'scores'},[
    el('section',{class:'card scorebox'},[big('Keyword match',r.kw),big('Resume quality',r.score),el('span',{class:'sub'},'Report ID '+r.id)]),
    el('div',{class:'pair'},[el('section',{class:'card'},[el('h2',{},'Resume quality breakdown')].concat(rows)),
      el('section',{class:'card'},[el('h2',{},'Fix these first'),r.fixes.length?el('ol',{},r.fixes.map(function(f){return el('li',{},f)})):el('p',{},'Nothing major to fix.')])])]);
  $('questions').before(box);
}

/* ---------- improve resume ---------- */
function drawImprove(){
  var box=$('improve');box.textContent='';var it=current;if(!it)return;
  var out=el('textarea',{'aria-label':'Final resume'}),after=el('p',{class:'sub'}),chosen=[];out.value=it.r.text;
  function update(){
    if(!chosen.length){out.value=it.r.text;return}
    var lines=it.r.text.split('\n'),add='Additional skills: '+chosen.join(', ');
    var i=lines.findIndex(function(l){var t=l.toLowerCase().replace(BULLET,'').trim();return t.split(' ').length<=5&&HEADINGS.skills.test(t)});
    if(i>=0)lines.splice(i+1,0,add);else lines.push('','Skills',add);
    out.value=lines.join('\n');
  }
  var ticks=it.r.missing.filter(function(k){return k.skill}).map(function(k){
    return el('label',{},[el('input',{type:'checkbox',onchange:function(e){if(e.target.checked)chosen.push(k.name);else chosen.splice(chosen.indexOf(k.name),1);update()}}),k.name]);
  });
  var base=it.name.replace(/[^A-Za-z0-9 ]/g,'').trim()||'candidate';
  box.append(el('details',{class:'card'},[el('summary',{},'Improve this resume ('+it.name+')'),
    el('p',{class:'label'},'ADD MISSING SKILLS (tick only skills the person really has)'),el('div',{class:'ticks'},ticks),out,
    el('div',{class:'row'},[
      btn('Check new score',async function(){try{var n=await api('/api/analyze',{method:'POST',body:{resume:out.value,jd:it.jd,title:it.role}});after.textContent='Keyword match changes from '+it.r.kw+' to '+n.kw+'.'}catch(e){say(e.message)}}),
      btn('Download Word',async function(){try{save(base+' resume.docx',await docx(out.value))}catch(e){say('Word could not be created. Download the text file.')}}),
      btn('Download Text',function(){save(base+' resume.txt',out.value)})]),after]));
}

/* ---------- form ---------- */
function open(it){current=it;drawResult();drawScores();drawQuestions();drawImprove()}
function mode(upload){
  $('tab-upload').className=upload?'on':'';$('tab-paste').className=upload?'':'on';
  $('jd').hidden=upload;$('jdbox').hidden=!upload;
}
function clearForm(){$('cvfile').value='';$('jdfile').value='';$('jd').value='';$('saved').value='';$('deljd').hidden=true;$('jdnote').textContent=''}
async function readFile(file){
  var image=/\.(png|jpe?g)$/i.test(file.name);
  try{
    if(file.size>5*1024*1024)throw new Error('Each file must be 5 MB or smaller.');
    if(!image){
      var form=new FormData();form.append('file',file);
      try{return (await api('/api/extract',{method:'POST',body:form})).text}
      catch(e){if(!(/\.pdf$/i.test(file.name)&&/scanned image/.test(e.message)))throw e}
    }
    return await ocr(file,image);
  }catch(e){throw new Error(file.name+': '+e.message)}
}
/* scanned resumes: the text is read from the picture here in the browser */
var OCR='https://cdn.jsdelivr.net/npm/';
function loadScript(src){
  return new Promise(function(ok,fail){
    var s=el('script',{src:src});s.onload=ok;s.onerror=function(){s.remove();fail(new Error('The scan reader could not be downloaded. Check your internet connection.'))};document.head.append(s);
  });
}
async function ocr(file,image){
  $('go').textContent='Reading scanned file '+file.name+'… (can take a minute)';
  if(!window.Tesseract)await loadScript(OCR+'tesseract.js@5.1.1/dist/tesseract.min.js');
  var pages=[];
  if(image)pages.push(file);
  else{
    var doc=await pdfjsLib.getDocument({data:await file.arrayBuffer()}).promise;
    for(var p=1;p<=Math.min(doc.numPages,5);p++){
      var page=await doc.getPage(p),v=page.getViewport({scale:2}),c=el('canvas');c.width=v.width;c.height=v.height;
      await page.render({canvasContext:c.getContext('2d'),viewport:v}).promise;pages.push(c);
    }
  }
  var worker=await Tesseract.createWorker('eng'),text='';
  try{for(var i=0;i<pages.length;i++)text+=(await worker.recognize(pages[i])).data.text+'\n'}
  finally{await worker.terminate()}
  if(text.trim().length<40)throw new Error('No readable text found in this scan. Try a clearer copy.');
  return text.slice(0,60000);
}

/* ---------- saved job descriptions ---------- */
async function refreshJds(keep){
  try{saved=await api('/api/jds')}catch(e){say(e.message);return}
  var list=$('saved');list.textContent='';
  list.append.apply(list,options([['',saved.length?'Choose a saved job description ('+saved.length+')':'No saved job descriptions yet']].concat(saved.map(function(j){return [j.id,j.title]}))));
  list.value=keep||'';$('deljd').hidden=!list.value;
}
async function saveJd(){
  say('');$('jdnote').textContent='';
  var upload=$('jd').hidden,files=Array.from($('jdfile').files),list=[];
  try{
    if(upload){
      if(!files.length)throw new Error('Choose a job description file first.');
      for(var i=0;i<files.length;i++)list.push({text:await readFile(files[i]),file:files[i].name});
    }else list.push({text:$('jd').value,file:''});
    if(list.some(function(x){return clean(x.text).length<100}))throw new Error('Paste the full job description before saving it.');
    var last;for(var k=0;k<list.length;k++)last=await api('/api/jds',{method:'POST',body:list[k]});
    await refreshJds(last.id);$('jdnote').textContent=list.length>1?'Saved '+list.length+' job descriptions.':(last.new?'Saved: ':'Already saved: ')+last.title;
  }catch(e){say(e.message)}
  $('go').textContent='Analyze & Compare Resume';
}
$('saved').onchange=function(){
  var j=saved.filter(function(x){return String(x.id)===$('saved').value})[0];$('deljd').hidden=!j;$('jdnote').textContent='';
  if(j){mode(false);$('jd').value=j.text}
};
$('savejd').onclick=saveJd;
$('deljd').onclick=function(){
  var b=$('deljd');if(b.textContent!=='Confirm?'){b.textContent='Confirm?';return}
  api('/api/jds/'+$('saved').value,{method:'DELETE'}).then(function(){b.textContent='Delete';$('jd').value='';refreshJds()},function(e){say(e.message)});
};
$('deljd').onblur=function(){$('deljd').textContent='Delete'};
async function analyze(){
  if(busy)return;say('');
  var cvs=Array.from($('cvfile').files),upload=$('jd').hidden,jdFiles=Array.from($('jdfile').files),pasted=$('jd').value;
  if(!cvs.length){say('Choose at least one resume file.');return}
  if(upload&&!jdFiles.length){say('Choose at least one job description file.');return}
  if(!upload&&clean(pasted).length<100){say('Paste the full job description.');return}
  var go=$('go'),items=[],errors=[];busy=true;go.disabled=true;
  try{
    go.textContent='Reading files…';
    var jds=[];
    if(upload)for(var f=0;f<jdFiles.length;f++){try{jds.push({file:jdFiles[f].name,text:await readFile(jdFiles[f])})}catch(e){errors.push(e.message)}}
    else jds.push({file:'',text:pasted});
    for(var i=0;i<cvs.length&&jds.length;i++){
      var text;
      try{text=await readFile(cvs[i])}catch(e){errors.push(e.message);continue}
      for(var j=0;j<jds.length;j++){
        go.textContent='Analyzing resume '+(i+1)+' of '+cvs.length+'…';
        try{
          var d=await api('/api/screen',{method:'POST',body:{resume:text,jd:jds[j].text,file:cvs[i].name,jd_file:jds[j].file,threshold:threshold()}});
          items.push({r:d.r,name:d.name,role:d.role,work:d.work,exp:d.exp,file:cvs[i].name,src:cvs[i],jd:jds[j].text});
        }catch(e){errors.push(cvs[i].name+': '+e.message)}
      }
    }
  }finally{busy=false;go.disabled=false;go.textContent='Analyze & Compare Resume'}
  if(items.length){
    batch=items.sort(function(a,b){return b.r.kw-a.r.kw||(a.file<b.file?-1:1)});
    open(batch[0]);drawBoard();refreshHistory();
    if(!errors.length)clearForm();   // ready for the next upload
  }
  say(errors.join(' '));
}
$('tab-paste').onclick=function(){mode(false)};
$('tab-upload').onclick=function(){mode(true)};
$('threshold').oninput=function(){$('tval').textContent=threshold()+'%';if(current){drawResult();drawBoard()}};
$('go').onclick=analyze;
buildHistory();drawResult();
window.ATS={start:function(onlyMine){mine=onlyMine;picked=[];refreshHistory();refreshJds()}};
})();
