'use strict';
const $ = id => document.getElementById(id);
const nav = [...document.querySelectorAll('nav button')];
let data, demo=false, page=0, dirty=false, busy=false;
const sample = {server:'Moonlight Café',user:'Avery',members:1258,
 channels:{1:'welcome',2:'general'},warnings:[[12,'Ash','Sage','Repeated messages','2026-12-20 12:14']],
 leaders:[['Sage',820],['Rin',560],['Avery',210]],tickets:[['ticket-204','1']],
 settings:{prefix:'!',welcome:'1',levels:'on',tickets:'on',polls:'on',greeting:'Welcome to {server}, {user}! 🌷\nTry /help to get started.'}};
function gate(){
 data=null; dirty=false; demo=false; page=0;
 $('gate').hidden=false;
 for(const k of ['sample','panel','identity']) $(k).hidden=true;
}
async function api(path,body){
 const r=await fetch(path,body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{});
 if(!r.ok){
  if([401,403].includes(r.status)) gate();
  throw Error(({401:'Sign in again with a fresh /dashboard link.',403:'Access denied. Check your Manage Server permission.',409:'Settings changed elsewhere. Refresh before saving.',400:'Check your prefix, greeting and channel.'})[r.status]||'Unable to connect. Please retry.');
 }
 return r.json();
}
function settings(){
 return Object.fromEntries(Object.keys(data.settings).map(k=>[k,$(k).type==='checkbox'?($(k).checked?'on':'off'):$(k).value]));
}
function preview(){
 const s=settings();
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
 $('server').textContent=data.server;
 $('stats').textContent=data.members.toLocaleString()+' members  ·  '+data.tickets.length+' visible tickets';
 nav[3].hidden=data.warnings===null;
 if(nav[page].hidden) page=0;
 $('welcome').replaceChildren(new Option('Disabled','0'));
 for(const [id,name] of Object.entries(data.channels)) $('welcome').add(new Option('# '+name,id));
 for(const [key,value] of Object.entries(data.settings)){
  if($(key).type==='checkbox') $(key).checked=value==='on';
  else $(key).value=value;
 }
 if(!$('welcome').value){$('welcome').value='0';$('notice').textContent='The previous welcome channel is unavailable. Choose another channel or save to disable greetings.';}
 preview(); tab(page);
}
function tab(i){
 page=i;
 nav.forEach((el,j)=>el.classList.toggle('active',i===j));
 $('config').hidden=!!i; $('list').hidden=!i;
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
$('demo').onclick=()=>{demo=true; data=structuredClone(sample);render();};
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
  else data=await api('/api',{settings:s,previous:data.settings});
  dirty=false;
 }catch(err){$('state').textContent=err.message;$('notice').textContent=err.message;}
 finally{
  busy=false;document.querySelectorAll('button,input,select,textarea').forEach(el=>el.disabled=false);
  if(data&&!dirty){render();$('state').textContent=demo?'Saved in demo':'Changes saved';}
 }
};
$('out').onclick=async()=>{try{if(!demo)await api('/logout',{});gate();$('notice').textContent='';}catch(e){$('notice').textContent=e.message;}};
$('refresh').onclick=async()=>{
 if(dirty&&!confirm('Discard unsaved changes?'))return;
 try{if(!demo)data=await api('/api');render();}catch(e){$('notice').textContent=e.message;}
};
async function start(){
 const key=new URLSearchParams(location.hash.slice(1)).get('key');
 history.replaceState(null,'','/');
 try{
  if(key)await api('/login',{key});
  data=await api('/api');render();
 }catch(e){if(key||!e.message.startsWith('Sign in again'))$('notice').textContent=e.message;}
}
start();
