'use strict';
const $ = id => document.getElementById(id);
const [overview,...nav] = document.querySelectorAll('nav button');
nav.push(overview);
let data, demo=false, page=4, dirty=false, busy=false;
const sample = {server:'Moonlight Café',user:'Avery',members:1258,
 channels:{1:'welcome',2:'general'},warnings:[[12,'Ash','Sage','Repeated messages','2026-12-20 12:14']],
 leaders:[['Sage',820],['Rin',560],['Avery',210]],tickets:[['ticket-204','1']],
 settings:{replies:[['hello','Welcome to {server}, {user}!']],prefix:'!',welcome:'1',levels:'on',tickets:'on',polls:'on',greeting:'Welcome to {server}, {user}! 🌷\nTry /help to get started.'}};
function gate(){
 data=null; dirty=false; demo=false; page=4;
 $('gate').hidden=false;
 for(const k of ['sample','panel','identity']) $(k).hidden=true;
}
async function api(path,body){
 const r=await fetch(path,body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{});
 if(!r.ok){
  if([401,403].includes(r.status)) gate();
  if(r.status===400){const msg=await r.text();throw Error(msg.startsWith('400:')?'Check prefix, greeting and channel.':msg.slice(0,160));}
  throw Error(({401:'Sign in again with a fresh /dashboard link.',403:'Access denied. Check your Manage Server permission.',409:'Settings changed elsewhere. Refresh before saving.',400:'Check your prefix, greeting and channel.'})[r.status]||'Unable to connect. Please retry.');
 }
 return r.json();
}
function addRule(trigger='', reply=''){
 const container=$('replies');
 if(container.children.length>=20)return;
 const row=document.createElement('div');
 row.className='item';
 const key=document.createElement('input'),value=document.createElement('textarea');
 key.placeholder='Trigger, e.g. hello';key.value=trigger;key.maxLength=60;
 value.placeholder='Reply, e.g. Welcome to {server}, {user}!';value.value=reply;value.maxLength=500;
 for(const field of [key,value]){
  field.required=true;field.setAttribute('aria-label',field.placeholder);
  row.append(field);
 }
 const remove=document.createElement('button');
 remove.type='button';remove.textContent='Remove';
 remove.onclick=()=>{row.remove();preview();};
 row.append(remove);container.append(row);
}
$('addRule').onclick=()=>{addRule();preview();$('replies').lastElementChild.querySelector('input').focus();};
function rules(){
 return Array.from($('replies').children,row=>[row.children[0].value,row.children[1].value]);
}
function settings(){
 return Object.fromEntries(Object.keys(data.settings).map(k=>[k,k==='replies'?rules():$(k).type==='checkbox'?($(k).checked?'on':'off'):$(k).value]));
}
function preview(){
 const s=settings();
 $('ruleCount').textContent=s.replies.length+' / 20 replies · 5 seconds between replies per channel';
 $('addRule').disabled=s.replies.length>=20||busy;
 $('heading').textContent='♡ Welcome to '+data.server;
 $('message').textContent=s.greeting.replaceAll('{server}',()=>data.server).replaceAll('{user}',()=>'@'+data.user);
 $('caption').textContent=s.welcome==='0'?'Greetings disabled':'LOVESPOT • '+data.members+' members';
 $('example').textContent='Try '+s.prefix+'help or /help';
 dirty=JSON.stringify(s)!==JSON.stringify(data.settings);
 $('state').textContent=dirty?'Unsaved changes':'Up to date';
 $('save').disabled=$('reset').disabled=!dirty||busy;
}
function render(){
 $('notice').textContent='';
 $('gate').hidden=true; $('sample').hidden=!demo;
 $('panel').hidden=$('identity').hidden=false;
 $('user').textContent=data.user;
 $('out').textContent=demo?'Exit demo':'Sign out';
 $('switch').replaceChildren(...Object.entries(data.servers).map(([id,name])=>new Option(name,id)));
 $('switch').value=data.id;
 $('server').textContent=data.server;
 $('stats').textContent=data.members.toLocaleString()+' members  ·  '+data.tickets.length+' visible tickets';
 nav[3].hidden=data.warnings===null;
 if(nav[page].hidden) page=4;
 $('welcome').replaceChildren(new Option('Disabled','0'));
 for(const [id,name] of Object.entries(data.channels)) $('welcome').add(new Option('# '+name,id));
 for(const [key,value] of Object.entries(data.settings)){
  if(key==='replies'){$('replies').replaceChildren();for(const pair of value)addRule(...pair);continue;}
  if($(key).type==='checkbox') $(key).checked=value==='on';
  else $(key).value=value;
 }
 if(!$('welcome').value){$('welcome').value='0';$('notice').textContent='The previous welcome channel is unavailable. Choose another channel or save to disable greetings.';}
 preview(); tab(page);
}
function tab(i){
 page=i;
 nav.forEach((el,j)=>el.classList.toggle('active',i===j));
 $('config').hidden=!!i; $('list').hidden=!i||i===4;
 $('overview').hidden=i!==4;
 if(i===4){draw();return;}
 $('list').replaceChildren();
 if(!i)return;
 function add(parent,type,text){
  const el=document.createElement(type); el.textContent=text; parent.append(el); return el;
 }
 add($('list'),'h2',nav[i].textContent);
 const rows=[null,data.leaders,data.tickets,data.warnings][i];
 add($('list'),'small',[null,'Top 10 by XP','Open rooms you can view','Latest 30 warnings · UTC'][i]);
 if(!rows.length)add($('list'),'p','No entries yet.');
 rows.forEach(([a,b,c,d,e],j)=>{
  const row=add($('list'),'div',''); row.className='item';
  if(i===1){row.classList.add('row');add(row,'span',(j+1)+'. '+a);add(row,'b',b+' XP · Level '+Math.floor(b/100));}
  if(i===2){
   if(demo)add(row,'span','# '+a);
   else add(row,'a','# '+a+' ↗').href='https://discord.com/channels/'+data.id+'/'+b;
  }
  if(i===3){add(row,'b','#'+a+' · '+b);add(row,'div',d);add(row,'small',c+' · '+e);}
 });
}
nav.forEach((b,i)=>b.onclick=()=>tab(i));
$('demo').onclick=()=>{demo=true; makeDemo();render();};
$('copy').onclick=async()=>{try{await navigator.clipboard.writeText('/dashboard');$('copy').textContent='Copied ✓';}catch{$('copy').textContent='Type /dashboard';}};
$('reset').onclick=render;
$('config').oninput=preview;
$('config').onsubmit=async e=>{
 e.preventDefault();
 if(busy||!dirty)return;
 busy=true; $('state').textContent='Saving…';
 const s=settings();
 document.querySelectorAll('button,input,select,textarea').forEach(el=>el.disabled=true);
 try{
  if(demo)data.settings=s;
  else data=await api('/api?server='+data.id,{settings:s,previous:data.settings});
  dirty=false;
 }catch(err){$('state').textContent=err.message;$('notice').textContent=err.message;}
 finally{
  busy=false;document.querySelectorAll('button,input,select,textarea').forEach(el=>el.disabled=false);
  if(data&&!dirty){render();$('state').textContent=demo?'Saved in demo':'Changes saved';}
 }
};
$('out').onclick=async()=>{try{if(!demo)await api('/logout',{});gate();$('notice').textContent='';}catch(e){$('notice').textContent=e.message;}};
let demos;
function makeDemo(){
 const servers={'1':'Moonlight Café','2':'Rose Garden'};
 demos={};
 for(const id of Object.keys(servers)){
  const activity=Array.from({length:30},(_,i)=>[new Date(Date.now()-(29-i)*86400000).toISOString().slice(0,10),Math.round((200+95*Math.sin(i*1.4)+i*5)/Number(id)),(i*7+Number(id))%13,i%4]);
  demos[id]={...structuredClone(sample),id,servers,server:servers[id],activity,tracked:activity[0][0]};
 }
 Object.assign(demos['2'],{members:427,tickets:[],warnings:null,leaders:[['Ivy',350]]});
 demos['2'].settings.prefix='?';
 data=demos['1'];
}
function draw(){
 const rows=data.activity.slice(-Number($('range').value)).filter(r=>r[0]>=data.tracked);
 const n=Number($('metric').value);
 const total=k=>rows.reduce((sum,r)=>sum+r[k],0);
 const net=total(2)-total(3);
 $('metrics').replaceChildren();
 for(const [label,value] of [['Messages',total(1)],['Joins',total(2)],['Departures',total(3)],['Net change',net]]){
  const tile=document.createElement('div'),num=document.createElement('strong');
  tile.className='box';tile.textContent=label;
  num.textContent=(label==='Net change'&&net>0?'+':'')+value.toLocaleString();
  tile.append(num);$('metrics').append(tile);
 }
 const max=Math.max(1,...rows.map(r=>r[n]));
 $('chart').replaceChildren();
 for(const row of rows){
  const bar=document.createElement('button');
  const line=row[0]+'  ·  '+row[n].toLocaleString()+' '+$('metric').selectedOptions[0].text.toLowerCase();
  bar.title=line;bar.setAttribute('aria-label',line);
  bar.style.height=Math.max(1,row[n]*100/max)+'%';
  if(!row[n])bar.style.opacity='.25';
  bar.onclick=bar.onfocus=bar.onmouseenter=()=>{$('trend').textContent=line;};
  $('chart').append(bar);
 }
 $('first').textContent=rows[0]?.[0]||'';
 $('trend').textContent=rows.length?'Today · '+rows.at(-1)[n].toLocaleString()+' '+$('metric').selectedOptions[0].text.toLowerCase():'No data yet';
 $('scope').textContent='Tracking since '+data.tracked+' · UTC · Excludes bots. Counts reflect events LOVESPOT could see while online. Today is still in progress.';
}
$('range').onchange=$('metric').onchange=draw;
async function changeServer(id){
 if(dirty&&!confirm('Discard unsaved changes?')){$('switch').value=data.id;return;}
 $('panel').inert=true;$('out').disabled=true;
 try{
  const next=demo?demos[id]:await api('/api?server='+id);
  if(id!==data.id)page=4;
  data=next;render();
 }catch(e){if(data)$('switch').value=data.id;$('notice').textContent=e.message;}
 finally{$('panel').inert=false;$('out').disabled=false;}
}
$('switch').onchange=()=>changeServer($('switch').value);
$('refresh').onclick=()=>changeServer(data.id);
async function start(){
 const error=new URLSearchParams(location.search).get('error');
 if(error)$('notice').textContent=error==='access'?'You need Manage Server in a server with LOVESPOT.':'Login canceled or expired. Try again.';
 api('/methods').then(m=>{$('oauth').hidden=!m.discord;}).catch(()=>{});
 const key=new URLSearchParams(location.hash.slice(1)).get('key');
 history.replaceState(null,'','/');
 try{
  if(key)await api('/login',{key});
  data=await api('/api');render();
 }catch(e){if(key||!e.message.startsWith('Sign in again'))$('notice').textContent=e.message;}
}
start();
