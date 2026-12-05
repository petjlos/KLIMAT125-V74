'use strict';
// Shared model; original HTML is the view. Remote data is authoritative.
(()=>{
const remote=new URLSearchParams(location.search).get('remote')==='1', local=['localhost','127.0.0.1'].includes(location.hostname), qs=new URLSearchParams(location.search), $=by;
let state=KModel.fresh(), token='', role='view', connected=false,busy=false,polling=false, pending='',epoch=0, drawn='', noteDraft='';
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const say=msg=>{$('syncMessage').textContent=msg};
const key='klimat-v43-session', saved='klimat-v43-independent';
function updateBadge(){ $('syncStatus').textContent=remote?(connected?'● ĐỒNG BỘ PC · '+(role==='control'?'ĐIỀU KHIỂN':'CHỈ XEM'):'● CHƯA KẾT NỐI PC'):'● MÔ PHỎNG ĐỘC LẬP';$('syncRetry').hidden=!remote||connected||busy;$('syncConnect').hidden=remote;$('syncSave').hidden=remote; }
function apply(force=false){
 const tab=T.tab, oldNote=$('note')?.value, oldScenario=$('scenario')?.value;
 S={...state.S,errors:new Set(state.S.errors)};Object.assign(T,state.T,{physical:new Set(state.T.physical),tab});
 for(const [id,v] of Object.entries(state.inputs)){let el=$(id);if(el&&document.activeElement!==el)el.value=v}if(document.activeElement!==$('setSlider'))$('setSlider').value=state.inputs.setTemp;
 render();let stamp=JSON.stringify([tab,T.pump,T.inlet,T.outlet,T.source,T.confirmed,T.checked,[...T.physical],T.maint,T.events,S.power,S.run,S.trip]);
 if(force||stamp!==drawn){draw();if($('note')&&oldNote!==undefined)$('note').value=oldNote;if($('scenario')&&oldScenario){$('scenario').value=oldScenario;scenarioInfo()}drawn=stamp;}
 caps.forEach((e,i)=>e.style.outline=T.physical.has('f'+(i+1))?'3px solid red':'none');
 updateBadge();
 // Actual network write protection also exists in the server. Keep tabs and device inspection available.
 let denied=remote&&(!connected||role!=='control'||busy);
 document.querySelectorAll('button[onclick],input[onchange],input[oninput]').forEach(el=>{let code=[el.getAttribute('onclick'),el.getAttribute('onchange'),el.getAttribute('oninput')].join(' ');if(/syncCommand|togglePower|\bstart\(|\bstop\(|cycleMode|cycleInsulation|manualComp|\bfault\(|\breset\(|waterAction|verifyWater|\bmark\(|\binject\(|\brepair\(|modePick|stopMark/.test(code))el.disabled=denied;});
 for(const id of ['setSlider','setTemp','ambient','remoteTemp','valveSet'])$(id).disabled=denied;
 if(!remote){try{localStorage.setItem(saved,JSON.stringify(state))}catch(e){}}
}
// Disable the original local simulation and its journal mutation; render now reads shared state.
logic=()=>{};saveProgress=()=>{};log=msg=>say(msg);refresh=()=>apply(true);
async function api(path,body){const c=new AbortController(),timer=setTimeout(()=>c.abort(),5000);try{const r=await fetch(path,{method:body===undefined?'GET':'POST',headers:{'Content-Type':'application/json','X-Klimat-Token':token,'X-Klimat-Local':'1'},body:body===undefined?undefined:JSON.stringify(body),cache:'no-store',signal:c.signal});const q=await r.json();if(!r.ok){let e=Error(q.error||r.status);e.status=r.status;throw e}return q}finally{clearTimeout(timer)}}
window.syncCommand=async(cmd,arg=null)=>{
 if(busy)return;
 if(!remote){try{say(KModel.command(state,cmd,arg,false));apply(true)}catch(e){say(e.message)}return}
 if(!connected||role!=='control'){say('Chưa có quyền điều khiển PC.');return}
 busy=true;epoch++;apply();try{const q=await api('/api/command',{cmd,arg});state=q.data;say(q.message)}catch(e){connected=false;say('Chưa xác nhận được lệnh: '+e.message)}finally{busy=false;epoch++;apply(true)}
};
// Bind all original switches and training controls to one command path.
togglePower=()=>syncCommand('power');start=which=>{if(which!==S.remote){say('Chọn đúng vị trí điều khiển trước START.');return}syncCommand('start')};stop=which=>{if(which!==S.remote){say('Sai vị trí điều khiển.');return}syncCommand('stop')};cycleMode=()=>syncCommand('mode',(S.mode+1)%3);modePick=n=>syncCommand('mode',n);cycleInsulation=()=>syncCommand('insulation');manualComp=()=>syncCommand('manual');fault=k=>syncCommand(k==='ice'?'ice':T.physical.has(k)?'repair':'fault',k==='ice'?null:k);reset=()=>syncCommand('reset');waterAction=k=>syncCommand('water',k);verifyWater=()=>syncCommand('verify');mark=(j,v)=>{if(T.checked[j]!==v)syncCommand('check',j)};inject=()=>syncCommand('fault',$('scenario').value);repair=()=>syncCommand('repair',$('scenario').value);
for(const id of ['ambient','remoteTemp','valveSet','setTemp','setSlider']){let el=$(id);el.onchange=()=>{let v=Number(el.value);if(!Number.isFinite(v))return;syncCommand(['setTemp','setSlider'].includes(id)?'target':'input',['setTemp','setSlider'].includes(id)?v:[id,v])};}
// No local switch can write to the remote model before permission.
let originalTab=tab;tab=i=>{originalTab(i);apply(true)};
function saveToken(){try{sessionStorage.setItem(key,token)}catch(e){}}
async function connect(){if(!remote||busy)return;busy=true;epoch++;updateBadge();try{let q;try{token=sessionStorage.getItem(key)||''}catch(e){}if(token){try{q=await api('/api/state')}catch(e){if(e.status!==401)throw e;token=''}}if(!q&&local)q=await api('/api/local',{});if(!q&&!local){if(!pending){let p=await api('/api/join',{role:qs.get('join')==='view'?'view':'control'});pending=p.key}say('Quét QR V6.8 để kết nối trực tiếp.');for(let j=0;j<100;j++){await sleep(1500);let p=await api('/api/join/status',{key:pending});if(p.token){q=p;pending='';break}if(p.status!=='pending'){pending='';throw Error('Yêu cầu bị từ chối hoặc hết hạn.')}}if(!q)throw Error('Chưa được duyệt.')}token=q.token||token;saveToken();state=q.data;role=q.role;connected=true;say('Đã kết nối PC.')}catch(e){connected=false;say('Chưa kết nối: '+e.message)}finally{busy=false;epoch++;apply(true)}}
async function poll(){if(!remote||!connected||busy||polling||document.hidden)return;polling=true;let n=epoch;try{let q=await api('/api/state');if(n===epoch&&!busy){state=q.data;apply()}}catch(e){if(n===epoch){connected=false;say('Mất kết nối PC. Lệnh đã khóa; mở độc lập nếu cần.');apply()}}finally{polling=false}}
$('syncRetry').onclick=connect;$('syncOpen').onclick=()=>{let ip=$('syncIP').value.trim(), parts=ip.split('.').map(Number);if(!/^\d{1,3}(\.\d{1,3}){3}$/.test(ip)||parts.some(n=>n>255)||!(parts[0]===10||parts[0]===192&&parts[1]===168||parts[0]===172&&parts[1]>=16&&parts[1]<=31||parts[0]===100&&parts[1]>=64&&parts[1]<=127)){say('Nhập IPv4 LAN hợp lệ.');return}try{localStorage.setItem('klimat-pc-ip',ip)}catch(e){}location.href='http://'+ip+':8765/mobile?remote=1'};try{$('syncIP').value=localStorage.getItem('klimat-pc-ip')||$('syncIP').value}catch(e){}
async function activeVersion(){const worker=navigator.serviceWorker.controller;if(!worker)return '';return new Promise(resolve=>{const channel=new MessageChannel();const timer=setTimeout(()=>{channel.port1.close();resolve('')},1200);channel.port1.onmessage=e=>{clearTimeout(timer);channel.port1.close();resolve(e.data)};worker.postMessage('KLIMAT_OFFLINE_VERSION',[channel.port2]);})}
async function offlineCheck(){let el=$('syncOffline');if(remote)return;if(!window.isSecureContext||!navigator.serviceWorker){el.textContent='Cần HTTPS để lưu Web App offline.';return}try{el.textContent='Đang kiểm tra…';await navigator.serviceWorker.register('sw.js',{updateViaCache:'none'});const end=Date.now()+25000;while(Date.now()<end){let c=await caches.open('klimat-v68-pc-full-v75-qr-gon');let paths=['index.html','model.js?v=75','app.js?v=68','manifest.webmanifest','icon180.png','icon192.png','icon512.png'];let reg=await navigator.serviceWorker.getRegistration();if(reg&&(await activeVersion())==='klimat-v68-pc-full-v75-qr-gon'&&(await Promise.all(paths.map(p=>c.match(new URL(p,reg.scope).href)))).every(Boolean)){el.textContent='✓ SẴN SÀNG OFFLINE. Thêm vào màn hình chính và thử chế độ máy bay.';return}await sleep(400)}throw Error('Chưa lưu đủ tài nguyên')}catch(e){el.textContent='Chưa sẵn sàng offline: '+e.message}}$('syncSave').onclick=offlineCheck;
if(!remote){try{const old=JSON.parse(localStorage.getItem(saved)||'null');if(old&&old.S&&old.T&&old.inputs){state=old;Object.assign(state.S,{power:false,run:false,comp:false,fan:false,heat:false,manual:false,demand:false});KModel.advance(state,0)}}catch(e){state=KModel.fresh()}}apply(true);if(remote){connect();setInterval(poll,500)}else{offlineCheck();setInterval(()=>{KModel.advance(state,.25);apply()},250)}
})();
