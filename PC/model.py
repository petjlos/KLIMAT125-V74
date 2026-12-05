# -*- coding: utf-8 -*-
"""KLIMAT 125 — giao diện cảm ứng Pythonista 3 cho iPhone.
Mô phỏng đào tạo độc lập hoặc kết nối PC qua LAN. Không dùng cho thiết bị thật.
"""
import json
import time
import math
from copy import deepcopy

FAULTS = dict(zip('inlet pump dry water hp lp temp crank f1 f2 f3 f4 f5 ins phase current fan hot leak blackout'.split(),
    ['Chưa mở van nước','Bơm chưa chạy','Bơm không có nước','Mất nước khi chạy','Áp suất cao','Áp suất thấp','Máy nén quá nhiệt','Bảo vệ cácte','Cháy F1','Cháy F2','Cháy F3','Cháy F4','Cháy F5','Cách điện thấp','Mất pha','Quá tải','Hỏng quạt','Bộ sấy quá nhiệt','Rò môi chất','Mất điện']))
MODES = ['SƯỞI ẤM','THÔNG GIÓ','LÀM LẠNH']
CHECK_NAMES = ['Bơm nước hoạt động','Van nước vào mở','Van nước ra mở','Có lưu lượng qua bình ngưng','Nguồn và các pha bình thường','Cầu chì F1–F5 tốt','Cách điện đạt yêu cầu','Tiếp địa an toàn','Dầu máy nén đạt yêu cầu','Không rò rỉ môi chất','Quạt và phin lọc bình thường','Bảo vệ sẵn sàng','Công tắc ở vị trí dừng ban đầu']
WATER = ('pump','inlet','outlet','source')
ISOLATE = ('ins','phase','leak','f1','f2','f3','f4','f5')

def initial():
    return dict(S=dict(power=False,run=False,auto=True,mode=2,level=2,remote=False,sensor=False,room=32,van=25,coil=25,hours=0,errors=[],trip=False,ice=False,defrost=False,manual=False,demand=False,opening=0,comp=False,heat=False,fan=False,insulation=0),T=dict(pump=False,inlet=False,outlet=False,source=True,confirmed=False,checked=[False]*13,physical=[],events=[],right=0,wrong=0,tab=0,stop=[False]*9,maint=[False]*6),inputs=dict(ambient=32,setTemp=25,valveSet=8,remoteTemp=32),muted=False)

def water_ok(t):
    return all(t[k] for k in WATER) and t['confirmed']

def conditions(d):
    s,t=d['S'],d['T']; f=t['physical']
    return [t['pump'],t['inlet'],t['outlet'],water_ok(t),not any(k in f for k in ('phase','blackout')),not any('f'+str(i) in f for i in range(1,6)), 'ins' not in f,True,True,'leak' not in f,'fan' not in f,not s['trip'] and not f,True]

def count(d):
    return sum(a and b for a,b in zip(d['T']['checked'],conditions(d)))

def log(d,msg,ok=True):
    t=d['T']; t['events'].insert(0,[time.strftime('%H:%M:%S'),msg]); del t['events'][500:]; t['right' if ok else 'wrong']+=1
    return msg

def trip(s,k):
    if k not in s['errors']: s['errors'].append(k)
    s.update(trip=True,run=False,manual=False)

def logic(d):
    s,t,i=d['S'],d['T'],d['inputs']
    if s['power'] and s['run'] and s['mode']==2 and not water_ok(t): trip(s,'water')
    if water_ok(t) and 'water' not in t['physical'] and 'water' in s['errors']: s['errors'].remove('water')
    ok=s['power'] and s['run'] and not s['trip'] and not s['errors']
    temp=i['remoteTemp'] if s['sensor'] else s['room']; sp=i['setTemp']
    if not ok or s['mode']==1: s['demand']=False
    elif s['mode']==2:
        if temp>=sp+1: s['demand']=True
        elif temp<=sp: s['demand']=False
    else:
        if temp<=sp-1: s['demand']=True
        elif temp>=sp: s['demand']=False
    if ok and s['mode']==2 and (s['ice'] or s['coil']<=1): s['defrost']=True
    if not ok or s['mode']!=2 or (not s['ice'] and s['coil']>=5): s['defrost']=False
    s['fan']=bool(ok)
    s['comp']=bool(ok and s['mode']==2 and not s['defrost'] and (s['demand'] if s['auto'] else s['manual']))
    s['heat']=bool(ok and s['mode']==0 and (s['demand'] if s['auto'] else True))
    s['opening']=max(10,min(100,50+8*(s['van']-i['valveSet']))) if s['comp'] else 0

def advance(d,seconds):
    s,i=d['S'],d['inputs']
    for _ in range(int(seconds*4)):
        logic(d); a=i['ambient']
        s['room']+=.012*(a-s['room'])+(.1*s['level'] if s['heat'] else 0)-(.24 if s['comp'] else 0)
        s['van']+=.1*((i['valveSet']+2-(s['opening']-50)*.025 if s['comp'] else a)-s['van'])
        s['coil']+=.045*((max(-2,s['van']-3) if s['comp'] else a)-s['coil'])
        if s['comp']: s['hours']+=.25/3600
    logic(d)

def command(d,cmd,arg=None,remote=False):
    s,t,i=d['S'],d['T'],d['inputs']
    ok=True; msg='Đã thực hiện'
    if cmd=='sensor':
        s['sensor']=not s['sensor']; msg='Cảm biến '+('từ xa' if s['sensor'] else 'tại chỗ')
    elif cmd=='insulation':
        s['insulation']=(s['insulation']+1)%4; msg='Đổi núm cách điện giả lập'
    elif cmd=='ice':
        s['ice']=not s['ice']
        if s['ice']: s['coil']=-1
        msg='Giả lập đóng băng '+('ON' if s['ice'] else 'OFF')
    elif cmd=='input':
        if not isinstance(arg,list) or len(arg)!=2 or arg[0] not in ('ambient','remoteTemp','valveSet') or type(arg[1]) not in (float,int) or not math.isfinite(arg[1]) or not (2 if arg[0]=='valveSet' else 0)<=arg[1]<=(20 if arg[0]=='valveSet' else 50): raise ValueError('Thông số không hợp lệ')
        i[arg[0]]=arg[1];msg='Cập nhật '+arg[0]
    elif cmd=='prepare':
        if s['power'] or s['run'] or s['trip'] or t['physical'] or s['errors']: ok=False; msg='Cần dừng, tắt nguồn, khắc phục và RESET trước.'
        else:
            for k in WATER: t[k]=True
            t['confirmed']=True; t['checked']=conditions(d); msg='Đã giả lập đủ 13 kiểm tra, bơm và van nước mở.'
    elif cmd=='power':
        if s['power']: s.update(power=False,run=False,manual=False); msg='Tắt nguồn'
        elif count(d)!=13 or s['trip'] or t['physical'] or s['errors']: ok=False; msg='Chưa đủ điều kiện cấp nguồn.'
        else: s['power']=True; msg='Bật nguồn'
    elif cmd=='location':
        if s['run']: ok=False; msg='Dừng máy trước khi đổi vị trí điều khiển.'
        else: s['remote']=not s['remote']; msg='Vị trí: '+('TỪ XA' if s['remote'] else 'TẠI CHỖ')
    elif cmd=='start':
        if remote and not s['remote']: ok=False; msg='Chuyển panel sang TỪ XA trước START.'
        elif not s['power'] or s['trip'] or s['errors'] or t['physical'] or count(d)!=13 or (s['mode']==2 and not water_ok(t)):
            ok=False; msg='START bị từ chối: kiểm tra nguồn, nước, 13 mục và bảo vệ.'
        else: s['run']=True; msg='START hợp lệ'
    elif cmd=='stop':
        # Dừng mô phỏng được phép từ cả hai phía; không tự khởi động lại.
        s.update(run=False,manual=False,demand=False); msg='STOP'
    elif cmd=='mode':
        if arg not in (0,1,2): raise ValueError('Chế độ không hợp lệ')
        s.update(mode=arg,manual=False,demand=False); msg=MODES[arg]
    elif cmd=='target':
        if not math.isfinite(arg) or not 0<=arg<=50: raise ValueError('Nhiệt độ phải từ 0 đến 50°C')
        i['setTemp']=arg; msg='Nhiệt độ đặt: '+str(arg)
    elif cmd=='level':
        if arg not in (1,2,3): raise ValueError('Cấp sưởi 1–3')
        s['level']=arg; msg='Cấp sưởi '+str(arg)
    elif cmd=='auto': s['auto']=not s['auto']; s['manual']=False; msg='Tự động' if s['auto'] else 'Thủ công'
    elif cmd=='manual':
        if not s['power'] or not s['run'] or s['trip'] or s['auto'] or s['mode']!=2 or s['remote']:
            ok=False; msg='Chỉ dùng khi chạy lạnh, thủ công, tại chỗ, không lỗi.'
        else: s['manual']=not s['manual']; msg='Đổi yêu cầu máy nén'
    elif cmd=='water':
        if arg not in WATER: raise ValueError('Tên thiết bị nước không hợp lệ')
        t[arg]=not t[arg]
        if not all(t[k] for k in WATER): t['confirmed']=False
        msg='Đổi trạng thái nước: '+arg
    elif cmd=='verify': t['confirmed']=all(t[k] for k in WATER); ok=t['confirmed']; msg='Đã xác nhận lưu lượng' if ok else 'Không có lưu lượng'
    elif cmd=='fault':
        if arg not in FAULTS: raise ValueError('Sự cố không hợp lệ')
        if arg=='water' and not s['comp']: ok=False; msg='Cần máy nén đang chạy để thử mất nước.'
        else:
            if arg not in t['physical']: t['physical'].append(arg)
            if arg in ('inlet','pump'): t[arg]=False
            if arg in ('dry','water'): t['source']=False
            if not all(t[k] for k in WATER): t['confirmed']=False
            if arg=='blackout': s['power']=False; t['checked']=[False]*13
            trip(s,arg); msg='Giả lập: '+FAULTS[arg]
    elif cmd=='repair':
        if arg not in t['physical']: ok=False; msg='Không có sự cố này.'
        elif arg in ISOLATE and s['power']: ok=False; msg='Cần tắt nguồn trước khi xác nhận sửa lỗi.'
        elif arg in ('inlet','pump','dry','water') and not water_ok(t): ok=False; msg='Khôi phục bơm, van, nguồn và xác nhận nước trước.'
        else:
            t['physical'].remove(arg)
            if arg in s['errors']: s['errors'].remove(arg)
            msg='Đã khắc phục mô phỏng: '+FAULTS[arg]
    elif cmd=='reset':
        if t['physical'] or ('water' in s['errors'] and not water_ok(t)): ok=False; msg='Chưa khắc phục nguyên nhân.'
        else: s.update(errors=[],trip=False,run=False,manual=False,demand=False,ice=False,defrost=False); msg='RESET — cần START lại'
    else: raise ValueError('Lệnh không hợp lệ')
    logic(d); return log(d,msg,ok)
