window.KModel=(()=>{
const FAULTS={"inlet": "Chưa mở van nước", "pump": "Bơm chưa chạy", "dry": "Bơm không có nước", "water": "Mất nước khi chạy", "hp": "Áp suất cao", "lp": "Áp suất thấp", "temp": "Máy nén quá nhiệt", "crank": "Bảo vệ cácte", "f1": "Cháy F1", "f2": "Cháy F2", "f3": "Cháy F3", "f4": "Cháy F4", "f5": "Cháy F5", "ins": "Cách điện thấp", "phase": "Mất pha", "current": "Quá tải", "fan": "Hỏng quạt", "hot": "Bộ sấy quá nhiệt", "leak": "Rò môi chất", "blackout": "Mất điện"};
const CHECKS=["Bơm nước hoạt động", "Van nước vào mở", "Van nước ra mở", "Có lưu lượng qua bình ngưng", "Nguồn và các pha bình thường", "Cầu chì F1–F5 tốt", "Cách điện đạt yêu cầu", "Tiếp địa an toàn", "Dầu máy nén đạt yêu cầu", "Không rò rỉ môi chất", "Quạt và phin lọc bình thường", "Bảo vệ sẵn sàng", "Công tắc ở vị trí dừng ban đầu"];
const INITIAL={"S": {"power": false, "run": false, "auto": true, "mode": 2, "level": 2, "remote": false, "sensor": false, "room": 32, "van": 25, "coil": 25, "hours": 0, "errors": [], "trip": false, "ice": false, "defrost": false, "manual": false, "demand": false, "opening": 0, "comp": false, "heat": false, "fan": false, "insulation": 0}, "T": {"pump": false, "inlet": false, "outlet": false, "source": true, "confirmed": false, "checked": [false, false, false, false, false, false, false, false, false, false, false, false, false], "physical": [], "events": [], "right": 0, "wrong": 0, "tab": 0, "stop": [false, false, false, false, false, false, false, false, false], "maint": [false, false, false, false, false, false]}, "inputs": {"ambient": 32, "setTemp": 25, "valveSet": 8, "remoteTemp": 32}, "muted": false};
const MODES=['SƯỞI ẤM','THÔNG GIÓ','LÀM LẠNH'];
const WATER=['pump','inlet','outlet','source'], ISOLATE=['ins','phase','leak','f1','f2','f3','f4','f5'];
const MAINT=['Ngừng máy, cô lập nguồn','Kiểm tra bên ngoài','Kiểm tra phin lọc khí','Kiểm tra đường nước','Kiểm tra tình trạng bảo vệ','Ghi nhận kết quả bảo dưỡng'];
const fresh=()=>JSON.parse(JSON.stringify(INITIAL));
const waterOK=t=>WATER.every(k=>t[k])&&t.confirmed;
function conditions(d){let {S:s,T:t}=d,f=t.physical;return [t.pump,t.inlet,t.outlet,waterOK(t),!['phase','blackout'].some(k=>f.includes(k)),![1,2,3,4,5].some(n=>f.includes('f'+n)),!f.includes('ins'),true,true,!f.includes('leak'),!f.includes('fan'),!s.trip&&!f.length,true]}
function count(d){return conditions(d).filter((v,n)=>v&&d.T.checked[n]).length}
function log(d,msg,ok=true){d.T.events.unshift([new Date().toLocaleTimeString('vi-VN'),msg]);d.T.events=d.T.events.slice(0,500);d.T[ok?'right':'wrong']++;return msg}
function trip(s,k){if(!s.errors.includes(k))s.errors.push(k);Object.assign(s,{trip:true,run:false,manual:false})}
function logic(d){let {S:s,T:t,inputs:i}=d;if(s.power&&s.run&&s.mode===2&&!waterOK(t))trip(s,'water');if(waterOK(t)&&!t.physical.includes('water'))s.errors=s.errors.filter(k=>k!=='water');let ok=s.power&&s.run&&!s.trip&&!s.errors.length, temp=s.sensor?i.remoteTemp:s.room,sp=i.setTemp;
if(!ok||s.mode===1)s.demand=false;else if(s.mode===2){if(temp>=sp+1)s.demand=true;else if(temp<=sp)s.demand=false}else{if(temp<=sp-1)s.demand=true;else if(temp>=sp)s.demand=false}
if(ok&&s.mode===2&&(s.ice||s.coil<=1))s.defrost=true;if(!ok||s.mode!==2||(!s.ice&&s.coil>=5))s.defrost=false;
s.fan=!!ok;s.comp=!!(ok&&s.mode===2&&!s.defrost&&(s.auto?s.demand:s.manual));s.heat=!!(ok&&s.mode===0&&(s.auto?s.demand:true));s.opening=s.comp?Math.max(10,Math.min(100,50+8*(s.van-i.valveSet))):0;}
function advance(d,seconds){let {S:s,inputs:i}=d;for(let n=0;n<Math.floor(seconds*4);n++){logic(d);let a=i.ambient;s.room+=.012*(a-s.room)+(s.heat?.1*s.level:0)-(s.comp?.24:0);s.van+=.1*((s.comp?i.valveSet+2-(s.opening-50)*.025:a)-s.van);s.coil+=.045*((s.comp?Math.max(-2,s.van-3):a)-s.coil);if(s.comp)s.hours+=.25/3600}logic(d)}
function command(d,cmd,arg=null,remote=false){let {S:s,T:t,inputs:i}=d,ok=true,msg='Đã thực hiện';const fail=m=>{ok=false;msg=m};switch(cmd){
case 'sensor':s.sensor=!s.sensor;msg='Cảm biến '+(s.sensor?'từ xa':'tại chỗ');break;
case 'insulation':s.insulation=(s.insulation+1)%4;msg='Đổi núm cách điện giả lập';break;
case 'ice':s.ice=!s.ice;if(s.ice)s.coil=-1;msg='Giả lập đóng băng '+(s.ice?'ON':'OFF');break;
case 'input':if(!Array.isArray(arg)||!['ambient','remoteTemp','valveSet'].includes(arg[0])||!Number.isFinite(arg[1])||arg[1]<(arg[0]==='valveSet'?2:0)||arg[1]>(arg[0]==='valveSet'?20:50))throw Error('Thông số không hợp lệ');i[arg[0]]=arg[1];msg='Cập nhật '+arg[0];break;
case 'prepare':if(s.power||s.run||s.trip||t.physical.length||s.errors.length)fail('Cần dừng, tắt nguồn, khắc phục và RESET trước.');else{WATER.forEach(k=>t[k]=true);t.confirmed=true;t.checked=conditions(d);msg='Đã giả lập đủ 13 kiểm tra.'}break;
case 'power':if(s.power){Object.assign(s,{power:false,run:false,manual:false});msg='Tắt nguồn'}else if(count(d)!==13||s.trip||t.physical.length||s.errors.length)fail('Chưa đủ điều kiện cấp nguồn.');else{s.power=true;msg='Bật nguồn'}break;
case 'location':if(s.run)fail('Dừng máy trước khi đổi vị trí điều khiển.');else{s.remote=!s.remote;msg='Vị trí: '+(s.remote?'TỪ XA':'TẠI CHỖ')}break;
case 'start':if(remote&&!s.remote)fail('Chuyển panel sang TỪ XA trước START.');else if(!s.power||s.trip||s.errors.length||t.physical.length||count(d)!==13||(s.mode===2&&!waterOK(t)))fail('START bị từ chối: kiểm tra nguồn, nước, 13 mục và bảo vệ.');else{s.run=true;msg='START hợp lệ'}break;
case 'stop':Object.assign(s,{run:false,manual:false,demand:false});msg='STOP';break;
case 'mode':if(![0,1,2].includes(arg))throw Error('Chế độ không hợp lệ');Object.assign(s,{mode:arg,manual:false,demand:false});msg=MODES[arg];break;
case 'target':if(!Number.isFinite(arg)||arg<0||arg>50)throw Error('Nhiệt độ phải từ 0 đến 50°C');i.setTemp=arg;msg='Nhiệt độ đặt: '+arg;break;
case 'level':if(![1,2,3].includes(arg))throw Error('Cấp sưởi 1–3');s.level=arg;msg='Cấp sưởi '+arg;break;
case 'auto':s.auto=!s.auto;s.manual=false;msg=s.auto?'Tự động':'Thủ công';break;
case 'manual':if(!s.power||!s.run||s.trip||s.auto||s.mode!==2||s.remote)fail('Chỉ dùng khi chạy lạnh, thủ công, tại chỗ, không lỗi.');else{s.manual=!s.manual;msg='Đổi yêu cầu máy nén'}break;
case 'water':if(!WATER.includes(arg))throw Error('Thiết bị nước không hợp lệ');t[arg]=!t[arg];if(!WATER.every(k=>t[k]))t.confirmed=false;msg='Đổi trạng thái nước: '+arg;break;
case 'verify':t.confirmed=WATER.every(k=>t[k]);ok=t.confirmed;msg=ok?'Đã xác nhận lưu lượng':'Không có lưu lượng';break;
case 'fault':if(!Object.prototype.hasOwnProperty.call(FAULTS,arg))throw Error('Sự cố không hợp lệ');if(arg==='water'&&!s.comp)fail('Cần máy nén đang chạy để thử mất nước.');else{if(!t.physical.includes(arg))t.physical.push(arg);if(['inlet','pump'].includes(arg))t[arg]=false;if(['dry','water'].includes(arg))t.source=false;if(!WATER.every(k=>t[k]))t.confirmed=false;if(arg==='blackout'){s.power=false;t.checked.fill(false)}trip(s,arg);msg='Giả lập: '+FAULTS[arg]}break;
case 'repair':if(!t.physical.includes(arg))fail('Không có sự cố này.');else if(ISOLATE.includes(arg)&&s.power)fail('Cần tắt nguồn trước khi xác nhận sửa lỗi.');else if(['inlet','pump','dry','water'].includes(arg)&&!waterOK(t))fail('Khôi phục bơm, van, nguồn và xác nhận nước trước.');else{t.physical=t.physical.filter(k=>k!==arg);s.errors=s.errors.filter(k=>k!==arg);msg='Đã khắc phục mô phỏng: '+FAULTS[arg]}break;
case 'reset':if(t.physical.length||(s.errors.includes('water')&&!waterOK(t)))fail('Chưa khắc phục nguyên nhân.');else{Object.assign(s,{errors:[],trip:false,run:false,manual:false,demand:false,ice:false,defrost:false});msg='RESET — cần START lại'}break;
case 'check':if(!Number.isInteger(arg)||arg<0||arg>=13)throw Error('Mục kiểm tra không hợp lệ');if(s.power||s.run)fail('Tắt nguồn và dừng trước khi kiểm tra.');else if(!conditions(d)[arg])fail('Chưa đủ điều kiện: '+CHECKS[arg]);else{t.checked[arg]=!t.checked[arg];msg='Kiểm tra: '+CHECKS[arg]}break;
case 'maint':if(!Number.isInteger(arg)||arg<0||arg>=6)throw Error('Mục bảo dưỡng không hợp lệ');if(s.power||s.run)fail('Tắt nguồn và dừng trước khi ghi nhận bảo dưỡng.');else{t.maint[arg]=!t.maint[arg];msg='Bảo dưỡng: '+MAINT[arg]}break;
case 'note':if(typeof arg!=='string'||!arg.trim()||arg.length>300)throw Error('Ghi chú từ 1–300 ký tự');msg='Ghi chú: '+arg.trim();break;
default:throw Error('Lệnh không hợp lệ');}logic(d);return log(d,msg,ok)}
if(typeof module!=='undefined')module.exports={fresh,command,advance,count,FAULTS,WATER,waterOK};

return {fresh,command,advance,count,conditions};})();
