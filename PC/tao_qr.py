"""Generate a printable QR for an existing URL, no external services."""
import struct,zlib,ipaddress
from pathlib import Path
from urllib.parse import urlsplit
import qrcode
def make_png(url,path):
    qr=qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M,border=4);qr.add_data(url);qr.make(fit=True);mat=qr.get_matrix();scale=max(8,640//len(mat));n=len(mat)*scale
    rows=b''.join((b'\x00'+b''.join((b'\x00' if v else b'\xff')*scale for v in row))*scale for row in mat)
    def chunk(name,data):return struct.pack('>I',len(data))+name+data+struct.pack('>I',zlib.crc32(name+data)&0xffffffff)
    Path(path).write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',n,n,8,0,0,0,0))+chunk(b'IDAT',zlib.compress(rows))+chunk(b'IEND',b''))
if __name__=='__main__':
    print('Chay START.bat. Mo http://127.0.0.1:8765/admin-v68 va tai QR Dieu khien.')
    print('QR can khoa xac thuc cua may chu. Khong dung QR chi chua IP.')
