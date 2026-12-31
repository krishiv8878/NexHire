// Small text helpers used by the screens. Scoring happens in Python (app/engine.py).
function clean(t){return String(t||'').normalize('NFKC').replace(/\r\n?/g,'\n').replace(/[\u2018\u2019]/g,"'").replace(/[\u201C\u201D]/g,'"').replace(/[\u2013\u2014]/g,'-').replace(/\u00AD/g,'').replace(/[ \t\u00A0]+/g,' ').replace(/ ?\n ?/g,'\n').trim()}
function esc(s){return s.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')}
function rx(term,name){return new RegExp('(^|[^a-z0-9+#])('+esc(term)+')(?![a-z0-9+#])'+(name==='excel'?'(?! (at|in)\\b)':''),'g')}
function count(text,forms){var n=0;forms.forEach(function(f){var m=text.match(rx(f,forms[0]));if(m)n+=m.length});return n}
var HEADINGS={summary:/^(professional |career )?(summary|profile|objective|about me)\b/,experience:/^(work |professional |relevant )?(experience|employment|work history|internships?)\b/,education:/^(education|academic)/,skills:/^(technical |key |core )?(skills|competencies)\b/,projects:/^(academic |personal |key )?projects\b/,other:/^(certifications?|achievements|awards|languages|interests|hobbies|declaration)\b/};
var BULLET=/^\s*([•●▪■◦‣∙·○*\-➢➤✓✔❖\uf0b7\uf0a7\uf0d8\uf0fc>]|\d+[.)])\s+/;
async function api(path,options){
  options=options||{};var headers={'X-Requested-With':'krishiv'};
  if(options.body&&!(options.body instanceof FormData)){headers['Content-Type']='application/json';options.body=JSON.stringify(options.body)}
  var res=await fetch(path,{method:options.method||'GET',headers:headers,body:options.body});
  var data=await res.json().catch(function(){return {}});
  if(!res.ok){var e=new Error(typeof data.detail==='string'?data.detail:res.status===422?'Check the details you entered. Passwords need at least 8 characters.':'Something went wrong. Try again.');e.status=res.status;throw e}
  return data;
}
