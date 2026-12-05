"""Optional outbound Telegram alerts. No bot commands or remote control."""
import json, queue, threading, urllib.request, urllib.error, time, re
from pathlib import Path
CONFIG=Path(__file__).with_name('telegram.local.json')
class Notifier:
    def __init__(self):
        self.q=queue.Queue(maxsize=200);self.enabled=False;self.status='Chưa cấu hình Telegram';self.token='';self.chat=''
        try:
            d=json.loads(CONFIG.read_text(encoding='utf-8'));self.token=d['token'];self.chat=str(d['chat_id'])
            if not re.fullmatch(r'\d+:[A-Za-z0-9_-]+',self.token) or not re.fullmatch(r'-?\d+',self.chat):raise ValueError()
            self.enabled=True;self.status='Đã bật Telegram; chờ sự cố';threading.Thread(target=self.worker,daemon=True).start()
        except (OSError,ValueError,KeyError,TypeError):pass
    def push(self,e):
        if self.enabled:
            try:self.q.put_nowait(dict(e))
            except queue.Full:self.status='Hàng đợi Telegram đầy; cảnh báo LAN vẫn hoạt động'
    def worker(self):
        while True:
            e=self.q.get();ok=False
            for delay in (0,3,10):
                if delay:time.sleep(delay)
                try:
                    send(self.token,self.chat,'KLIMAT 125 — SỰ CỐ MÔ PHỎNG\n'+e['time']+' · '+e['label']+'\nKiểm tra panel. Không tự khởi động lại.');ok=True;break
                except Exception:pass
            self.status='Telegram: gửi thành công' if ok else 'Telegram: gửi thất bại (kiểm tra Internet/cấu hình)';self.q.task_done()
def send(token,chat,text):
    req=urllib.request.Request('https://api.telegram.org/bot'+token+'/sendMessage',data=json.dumps({'chat_id':chat,'text':text},ensure_ascii=False).encode(),headers={'Content-Type':'application/json'},method='POST')
    with urllib.request.urlopen(req,timeout=10) as r:
        if not json.load(r).get('ok'):raise RuntimeError('Telegram rejected message')
if __name__=='__main__':
    import getpass
    print('Tao bot rieng voi @BotFather, mo chat bot va nhan Start. Nhap chat ID cua ban. Token luu cuc bo, khong chia se.')
    token=getpass.getpass('Bot token: ').strip();chat=input('Chat ID: ').strip()
    if not re.fullmatch(r'\d+:[A-Za-z0-9_-]+',token) or not re.fullmatch(r'-?\d+',chat):raise SystemExit('Token/chat ID khong hop le')
    try:send(token,chat,'KLIMAT 125: Thong bao kiem tra ket noi thanh cong.')
    except Exception:raise SystemExit('Gui thu that bai. Kiem tra token, chat ID, Internet va Start bot.')
    CONFIG.write_text(json.dumps({'token':token,'chat_id':chat}),encoding='utf-8');print('Da luu. Khoi dong lai START.bat. Khong chia se telegram.local.json.')
