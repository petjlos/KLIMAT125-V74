"""KLIMAT 125 Sync V3: simulated equipment only, trusted LAN HTTP."""
import json, secrets, threading, time, socket, webbrowser, ipaddress, base64, html, hashlib, uuid, subprocess, os, atexit
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlsplit
import qrcode
from model import initial, advance, command, conditions, CHECK_NAMES, log, FAULTS
from notify import Notifier
BASE=Path(__file__).resolve().parent/'web'
PORT=8765
ALERTS=[]; ALERT_SEQ=0; LAST_FAULTS=set(); BOOT=secrets.token_hex(12); NOTIFIER=Notifier()
D=initial(); LOCK=threading.RLock(); ADMIN=secrets.token_urlsafe(32)
PAIR_TTL=300; SESSION_TTL=8*3600; IDLE_TTL=1800
SESSIONS={}; PAIRS={}; DEADLINE=0; IPS=[]; PENDING={}; JOIN_TTL=180; ROOT=BASE.parent; CFG=ROOT/"config.json"
PAIR_FILE=ROOT/"pairing.local.json"
MAINT=['Ngừng máy, cô lập nguồn','Kiểm tra bên ngoài','Kiểm tra phin lọc khí','Kiểm tra đường nước','Kiểm tra tình trạng bảo vệ','Ghi nhận kết quả bảo dưỡng']
def lan_ips():
    found=set()
    try: found.update(socket.gethostbyname_ex(socket.gethostname())[2])
    except OSError: pass
    try:
        # UDP connect discovers the route; sends no packets.
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
            s.connect(('192.0.2.1',9)); found.add(s.getsockname()[0])
    except OSError: pass
    return sorted(x for x in found if is_lan(x))
def is_lan(x):
    try:
        a=ipaddress.IPv4Address(x)
        return any(a in ipaddress.IPv4Network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16','100.64.0.0/10','169.254.0.0/16'))
    except ValueError:return False
def rotate(revoke=False):
    global DEADLINE,PAIRS,IPS
    IPS=lan_ips(); DEADLINE=time.monotonic()+PAIR_TTL
    keys=None
    if not revoke:
        try:
            candidate=json.loads(PAIR_FILE.read_text(encoding='utf-8'))
            if all(isinstance(candidate.get(r),str) and len(candidate[r])==32 and all(c.isalnum() or c in '-_' for c in candidate[r]) for r in ('control','view')) and candidate['control']!=candidate['view']:
                keys=candidate
        except (OSError,ValueError,AttributeError): pass
    if keys is None:
        keys={r:secrets.token_urlsafe(24) for r in ('control','view')}
        tmp=PAIR_FILE.with_suffix('.tmp'); tmp.write_text(json.dumps(keys),encoding='utf-8'); tmp.replace(PAIR_FILE)
    PAIRS=keys
    if revoke:
        PENDING.clear()
        for token in list(SESSIONS):
            if not SESSIONS[token]['local']: del SESSIONS[token]
def prune():
    now=time.monotonic()
    for k,v in list(PENDING.items()):
        if now-v['created']>JOIN_TTL: del PENDING[k]
    for k,v in list(SESSIONS.items()):
        if now-v['created']>SESSION_TTL or now-v['last']>IDLE_TTL: del SESSIONS[k]
def new_session(role,local=False):
    prune()
    if len(SESSIONS)>=256: raise ValueError('Quá nhiều phiên kết nối')
    token=secrets.token_urlsafe(32); now=time.monotonic()
    SESSIONS[token]=dict(role=role,local=local,created=now,last=now)
    return token
def ble_id(key):
    return str(uuid.UUID(bytes=hashlib.sha256(("KLIMAT-BLE-ID:"+key).encode()).digest()[:16]))
def pair_url(ip,role):
    key=PAIRS[role]
    return f"http://{ip}:{PORT}/mobile?remote=1#pair={key}&ble={ble_id(key)}" if role=="control" else f"http://{ip}:{PORT}/mobile?remote=1#pair={key}"
def qr_svg(value):
    qr=qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M,border=4);qr.add_data(value);qr.make(fit=True)
    matrix=qr.get_matrix(); n=len(matrix)
    path=''.join('M%d %dh1v1h-1z'%(x,y) for y,row in enumerate(matrix) for x,black in enumerate(row) if black)
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {n} {n}" shape-rendering="crispEdges"><rect width="{n}" height="{n}" fill="white"/><path d="{path}" fill="black"/></svg>'
def execute(cmd,arg,remote):
    s,t=D['S'],D['T']
    if cmd in ('check','maint'):
        n=13 if cmd=='check' else 6
        if type(arg) is not int or not 0<=arg<n: raise ValueError('Invalid index')
        if s['power'] or s['run']: return log(D,'Tắt nguồn và dừng trước khi kiểm tra / bảo dưỡng.',False)
        if cmd=='check' and not conditions(D)[arg]: return log(D,'Chưa đủ điều kiện: '+CHECK_NAMES[arg],False)
        key='checked' if cmd=='check' else 'maint';t[key][arg]=not t[key][arg]
        return log(D,('Kiểm tra: '+CHECK_NAMES[arg]) if cmd=='check' else ('Bảo dưỡng: '+MAINT[arg]))
    if cmd=='note':
        if not isinstance(arg,str) or not arg.strip() or len(arg)>300: raise ValueError('Invalid note')
        return log(D,'Ghi chú: '+arg.strip())
    return command(D,cmd,arg,remote)
def capture_alerts():
    global ALERT_SEQ,LAST_FAULTS
    active=set(D['S']['errors'])|set(D['T']['physical'])
    for k in sorted(active-LAST_FAULTS):
        ALERT_SEQ+=1
        event={'id':ALERT_SEQ,'time':time.strftime('%d/%m/%Y %H:%M:%S'),'code':k,'label':FAULTS.get(k,k)}
        ALERTS.append(event); NOTIFIER.push(event)
    del ALERTS[:-100]; LAST_FAULTS=active

def snapshot(role,compact=False,**extra):
    data=D if not compact else dict(D,T=dict(D["T"],events=[]))
    return dict(data=data,role=role,alerts=ALERTS if not compact else ALERTS[-20:],boot=BOOT,**extra)

def ticker():
    while True:
        time.sleep(.25)
        with LOCK: advance(D,.25); capture_alerts()
FILES={'/pc-v69':'index.html','/pc-v68':'index.html','/pc-v65':'index.html','/pc-v64':'index.html','/pc-v63':'index.html','/':'index.html','/index.html':'index.html','/model.js':'model.js','/app.js':'app.js','/sw.js':'sw.js','/manifest.webmanifest':'manifest.webmanifest','/remote.webmanifest':'remote.webmanifest','/icon180.png':'icon180.png','/icon192.png':'icon192.png','/icon512.png':'icon512.png'}
FILES.update({'/mobile':'mobile.html','/mobile.html':'mobile.html','/mobile.js':'mobile.js','/qrscan.js':'qrscan.js','/diagram.js':'diagram.js','/original.html':'original.html'})
MIME={'.html':'text/html; charset=utf-8','.js':'text/javascript; charset=utf-8','.webmanifest':'application/manifest+json','.png':'image/png'}
class Handler(BaseHTTPRequestHandler):
    def reply(self,status,body,ctype='application/json; charset=utf-8'):
        self.send_response(status);self.send_header('Content-Type',ctype);self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','no-referrer');self.send_header('X-Frame-Options','SAMEORIGIN');self.end_headers();self.wfile.write(body)
    def obj(self,status,body): self.reply(status,json.dumps(body,ensure_ascii=False,allow_nan=False).encode())
    def local(self):return self.client_address[0]=='127.0.0.1' and self.headers.get('Host','') in (f'127.0.0.1:{PORT}',f'localhost:{PORT}')
    def ble(self):
        key=self.headers.get('X-Klimat-BLE','')
        return self.local() and bool(key) and secrets.compare_digest(key,PAIRS.get('control',''))
    def valid(self):
        if self.headers.get('X-Klimat-BLE') and (not self.ble() or urlsplit(self.path).path not in ('/api/pair','/api/state','/api/command')): return False
        host=self.headers.get('Host','');origin=self.headers.get('Origin')
        return host in [f'{x}:{PORT}' for x in ['127.0.0.1','localhost']+IPS] and (not origin or origin=='http://'+host) and (self.local() or is_lan(self.client_address[0]))
    def admin(self):return self.local() and secrets.compare_digest(self.headers.get('X-Klimat-Admin',''),ADMIN)
    def session(self):
        prune();v=SESSIONS.get(self.headers.get('X-Klimat-Token',''))
        if v and (not v['local'] or (self.local() and not self.ble())):v['last']=time.monotonic();return v
        return None
    def body(self):
        if self.headers.get('Content-Type','').split(';')[0]!='application/json':raise ValueError('Invalid type')
        n=int(self.headers.get('Content-Length','0'))
        if not 0<n<=8192:raise ValueError('Invalid length')
        q=json.loads(self.rfile.read(n))
        if not isinstance(q,dict):raise ValueError('Invalid body')
        return q
    def do_GET(self):
        if not self.valid():return self.obj(403,{'error':'Mạng/địa chỉ không được phép'})
        path=urlsplit(self.path).path
        if path in ('/','/index.html','/pc-v63','/pc-v64','/pc-v65','/pc-v68','/pc-v69') and not self.local() and 'remote=1' in urlsplit(self.path).query.split('&'):
            self.send_response(302);self.send_header('Location','/mobile?'+urlsplit(self.path).query);self.send_header('Content-Length','0');self.end_headers();return
        if path in ('/admin','/admin-v64','/admin-v65','/admin-v68','/admin-v69') and self.local():
            self.reply(200,(BASE/'admin.html').read_text(encoding='utf-8').replace('__ADMIN__',ADMIN).encode(),'text/html; charset=utf-8')
        elif path=='/api/admin':
            global IPS
            if not self.admin():return self.obj(403,{'error':'Chỉ quản trị trên PC'})
            with LOCK:
                IPS=lan_ips();prune();now=time.monotonic();self.obj(200,{'telegram':NOTIFIER.status,'ips':IPS or ['0.0.0.0'],'remaining':max(0,int(DEADLINE-now)),'pending':[{'id':v['id'],'ip':v['ip'],'role':v['role']} for v in PENDING.values() if v['status']=='pending'],'control':sum(v['role']=='control' and not v['local'] and now-v['last']<15 for v in SESSIONS.values()),'view':sum(v['role']=='view' and now-v['last']<15 for v in SESSIONS.values())})
        elif path=='/api/state':
            with LOCK:
                s=self.session()
                if not s:return self.obj(401,{'error':'Phiên hết hạn. Quét QR mới.'})
                self.obj(200,snapshot(s['role'],compact=self.ble()))
        elif path in FILES:
            f=BASE/FILES[path];body=f.read_bytes()
            if path in ('/','/index.html','/pc-v63','/pc-v64','/pc-v65','/pc-v68','/pc-v69'):
                try:
                    url=json.loads(CFG.read_text(encoding='utf-8')).get('public_url','')
                    if isinstance(url,str) and urlsplit(url).scheme=='https':
                        body=body.decode().replace('<span id="offlineFallback"></span>','<span id="offlineFallback"> · <a href="'+html.escape(url,quote=True)+'">Mở Web App offline</a></span>').encode()
                except (OSError,ValueError,TypeError,AttributeError):pass
            self.reply(200,body,MIME[f.suffix])
        else:self.obj(404,{'error':'Not found'})
    def do_POST(self):
        if not self.valid():return self.obj(403,{'error':'Mạng/địa chỉ không được phép'})
        try:
            q=self.body();path=urlsplit(self.path).path
            with LOCK:
                if path=='/api/local':
                    if not self.local() or self.headers.get('X-Klimat-Local')!='1':return self.obj(403,{'error':'Chỉ trên PC'})
                    token=new_session('control',True);return self.obj(200,snapshot('control',token=token))
                if path in ('/api/join','/api/join/status'):
                    return self.obj(403,{'error':'Quét QR điều khiển mới trên PC (V6.8). Không cần duyệt.'})
                if path=='/api/pair':
                    key=q.get('key','');role=next((r for r,k in PAIRS.items() if isinstance(key,str) and secrets.compare_digest(key,k)),None)
                    if not role:return self.obj(401,{'error':'QR sai hoặc đã bị thu hồi. Quét mã mới.'})
                    token=new_session(role);return self.obj(200,snapshot(role,compact=self.ble(),token=token))
                if path.startswith('/api/admin/'):
                    if not self.admin():return self.obj(403,{'error':'Chỉ quản trị trên PC'})
                    if path=='/api/admin/approve':
                        v=next((v for v in PENDING.values() if v['id']==q.get('id') and v['status']=='pending'),None)
                        if not v:return self.obj(404,{'error':'Yêu cầu không còn tồn tại'})
                        v['status']='approved' if q.get('approve') is True else 'denied';return self.obj(200,{'ok':True})
                    if path=='/api/admin/fixedqr':
                        ip=q.get('ip');role=q.get('role');public=q.get('public','')
                        if public:
                            u=urlsplit(public)
                            if u.scheme!='https' or not u.hostname or u.username or u.password or u.fragment or len(public)>500:return self.obj(400,{'error':'Nhập URL HTTPS cố định đã triển khai'})
                            link=public
                            try: CFG.write_text(json.dumps({'public_url':public}),encoding='utf-8')
                            except OSError: return self.obj(500,{'error':'Không lưu được địa chỉ Web App'})
                        else:
                            if ip not in (IPS or ['0.0.0.0']) or role not in ('control','view'):return self.obj(400,{'error':'Chọn địa chỉ LAN hợp lệ'})
                            link=pair_url(ip,role)
                        svg=qr_svg(link);return self.obj(200,{'url':link,'image':'data:image/svg+xml;base64,'+base64.b64encode(svg.encode()).decode()})
                    if path=='/api/admin/rotate':rotate(q.get('revoke') is True);return self.obj(200,{'ok':True})
                    if path=='/api/admin/qr':
                        ip=q.get('ip');role=q.get('role')
                        if ip not in (IPS or ['0.0.0.0']) or role not in PAIRS:return self.obj(400,{'error':'Chọn IP hợp lệ và tạo mã mới.'})
                        link=pair_url(ip,role)
                        svg=base64.b64encode(qr_svg(link).encode()).decode();return self.obj(200,{'url':link,'image':'data:image/svg+xml;base64,'+svg})
                    return self.obj(404,{'error':'Not found'})
                if path=='/api/command':
                    s=self.session()
                    if not s:return self.obj(401,{'error':'Phiên hết hạn. Quét QR mới.'})
                    if s['role']!='control':return self.obj(403,{'error':'Bạn chỉ có quyền quan sát.'})
                    msg=execute(q['cmd'],q.get('arg'),self.ble() or not self.local());capture_alerts();return self.obj(200,snapshot(s['role'],compact=self.ble(),message=msg))
                self.obj(404,{'error':'Not found'})
        except (ValueError,KeyError,TypeError,IndexError,OverflowError):self.obj(400,{'error':'Lệnh không hợp lệ hoặc quá nhiều phiên.'})
    def log_message(self,*args):pass
def start_ble():
    if os.name!='nt': return None
    exe=ROOT/'ble'/'bin'/'KlimatBle.exe'
    if not exe.is_file():
        print('BLE chua duoc bien dich. Chay BUILD_BLE.bat hoac chep artifact Windows BLE vao ble/bin. LAN van hoat dong.',flush=True);return None
    try:
        proc=subprocess.Popen([str(exe),str(PAIR_FILE),str(os.getpid())],cwd=str(ROOT))
        def stop():
            if proc.poll() is None:
                proc.terminate()
                try:proc.wait(timeout=3)
                except subprocess.TimeoutExpired:proc.kill()
        atexit.register(stop)
        return proc
    except OSError as e:print('Khong khoi dong duoc BLE:',e,flush=True);return None
if __name__=='__main__':
    rotate();server=ThreadingHTTPServer(('0.0.0.0',PORT),Handler);threading.Thread(target=ticker,daemon=True).start();ble_process=start_ble()
    print('KLIMAT 125 SYNC V6.9 LAN + BLE | MO PHONG DAO TAO',flush=True)
    print(f'QUAN LY QR: http://127.0.0.1:{PORT}/admin-v69',flush=True)
    for ip in IPS:print(f'LAN: {ip}',flush=True)
    if not IPS:print('Khong co IPv4 LAN. QR BLE van duoc tao; bat Bluetooth.',flush=True)
    print('Chi dung LAN tin cay. Khong mo port ra Internet. Ctrl+C de dung.',flush=True)
    webbrowser.open(f'http://127.0.0.1:{PORT}/admin-v69')
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:
        server.server_close()
        if ble_process and ble_process.poll() is None: ble_process.terminate()
