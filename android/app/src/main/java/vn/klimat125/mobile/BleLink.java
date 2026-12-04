package vn.klimat125.mobile;

import android.Manifest;
import android.app.Activity;
import android.bluetooth.*;
import android.bluetooth.le.*;
import android.content.Context;
import android.content.pm.PackageManager;
import android.os.*;
import org.json.JSONObject;
import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.util.*;
import javax.crypto.Cipher;
import javax.crypto.Mac;
import javax.crypto.spec.IvParameterSpec;
import javax.crypto.spec.SecretKeySpec;

/** BLE client for the local KLIMAT simulator. No Wi-Fi or Internet required. */
final class BleLink {
    interface Result { void complete(int id,int status,JSONObject payload); }
    static final int PERMISSION=78;
    static final UUID RX=UUID.fromString("a3125001-6b17-4a50-9e52-ec864ecad001"),TX=UUID.fromString("a3125002-6b17-4a50-9e52-ec864ecad001");
    final Activity activity; final Result result; final Handler h=new Handler(Looper.getMainLooper());
    JSONObject req; int id,stage,offset,mtu=23; UUID service; String key;
    BluetoothLeScanner scanner; ScanCallback scan; BluetoothGatt gatt; BluetoothGattCharacteristic rx,tx;
    byte[] challenge,wire; ByteArrayOutputStream output; Runnable deadline;
    BleLink(Activity a,Result r){activity=a;result=r;}
    void request(JSONObject q){h.post(()->{
        if(req!=null){result.complete(q.optInt("id"),0,error("Bluetooth đang xử lý."));return;}
        try{UUID wanted=UUID.fromString(q.getString("bleId"));String k=q.getString("bleKey");if(!k.matches("[A-Za-z0-9_-]{32}")||!wanted.equals(serviceId(k)))throw new Exception("QR BLE không hợp lệ.");
            if(!wanted.equals(service))closeGatt(); service=wanted;key=k;req=q;id=q.getInt("id");
            deadline=()->fail("Bluetooth không phản hồi. Kiểm tra START.bat, dịch vụ BLE và khoảng cách.");h.postDelayed(deadline,40000);
            if(!hasPermissions()){String[] p=Build.VERSION.SDK_INT>=31?new String[]{Manifest.permission.BLUETOOTH_SCAN,Manifest.permission.BLUETOOTH_CONNECT}:new String[]{Manifest.permission.ACCESS_FINE_LOCATION};activity.requestPermissions(p,PERMISSION);}else begin();
        }catch(Exception e){if(req!=null)fail(e.getMessage());else result.complete(q.optInt("id"),400,error("QR BLE không hợp lệ."));}
    });}
    boolean hasPermissions(){if(Build.VERSION.SDK_INT>=31)return activity.checkSelfPermission(Manifest.permission.BLUETOOTH_SCAN)==PackageManager.PERMISSION_GRANTED&&activity.checkSelfPermission(Manifest.permission.BLUETOOTH_CONNECT)==PackageManager.PERMISSION_GRANTED;return activity.checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION)==PackageManager.PERMISSION_GRANTED;}
    void permissionResult(){if(req==null)return;if(hasPermissions())begin();else fail("Chưa cấp quyền Bluetooth (hoặc Vị trí trên Android cũ).");}
    void begin(){try{
        if(gatt!=null&&rx!=null&&tx!=null){reset();return;}
        BluetoothManager m=(BluetoothManager)activity.getSystemService(Context.BLUETOOTH_SERVICE);BluetoothAdapter a=m==null?null:m.getAdapter();if(a==null||!a.isEnabled()){fail("Bật Bluetooth rồi quét lại QR.");return;}scanner=a.getBluetoothLeScanner();if(scanner==null){fail("Không mở được Bluetooth scanner.");return;}
        scan=new ScanCallback(){@Override public void onScanResult(int type,ScanResult r){h.post(()->{if(req==null||scan!=this)return;stopScan();try{gatt=r.getDevice().connectGatt(activity,false,callbacks,BluetoothDevice.TRANSPORT_LE);}catch(Exception e){fail("Không kết nối được BLE.");}});}@Override public void onScanFailed(int e){h.post(()->{if(scan==this)fail("Quét BLE thất bại: "+e);});}};
        scanner.startScan(Collections.singletonList(new ScanFilter.Builder().setServiceUuid(new ParcelUuid(service)).build()),new ScanSettings.Builder().setScanMode(ScanSettings.SCAN_MODE_LOW_LATENCY).build(),scan);
        ScanCallback current=scan;h.postDelayed(()->{if(req!=null&&scan==current)fail("Không tìm thấy PC qua Bluetooth. Kiểm tra KlimatBle.exe.");},14000);
    }catch(Exception e){fail("Bluetooth: "+e.getMessage());}}
    void stopScan(){if(scanner!=null&&scan!=null)try{scanner.stopScan(scan);}catch(Exception ignored){}scan=null;scanner=null;}
    void closeGatt(){stopScan();BluetoothGatt old=gatt;gatt=null;rx=null;tx=null;mtu=23;if(old!=null)try{old.disconnect();old.close();}catch(Exception ignored){}}
    void close(){h.post(()->{if(req!=null)fail("Đã ngắt Bluetooth.");else closeGatt();});}
    void fail(String s){closeGatt();finish(0,error(s==null?"Lỗi BLE":s));}
    void finish(int status,JSONObject data){if(req==null)return;h.removeCallbacks(deadline);int n=id;req=null;stage=0;result.complete(n,status,data);}
    static JSONObject error(String s){JSONObject q=new JSONObject();try{q.put("error",s);}catch(Exception ignored){}return q;}
    final BluetoothGattCallback callbacks=new BluetoothGattCallback(){
        @Override public void onConnectionStateChange(BluetoothGatt g,int status,int state){h.post(()->{if(g!=gatt)return;if(status!=BluetoothGatt.GATT_SUCCESS||state==BluetoothProfile.STATE_DISCONNECTED){if(req!=null)fail("Mất kết nối Bluetooth.");else closeGatt();return;}if(state==BluetoothProfile.STATE_CONNECTED){try{if(!g.requestMtu(185))discover(g);}catch(Exception e){discover(g);}}});}
        @Override public void onMtuChanged(BluetoothGatt g,int m,int status){h.post(()->{if(g!=gatt)return;if(status==0)mtu=m;discover(g);});}
        @Override public void onServicesDiscovered(BluetoothGatt g,int status){h.post(()->{if(g!=gatt||req==null)return;BluetoothGattService s=g.getService(service);if(status!=0||s==null||(rx=s.getCharacteristic(RX))==null||(tx=s.getCharacteristic(TX))==null){fail("Dịch vụ BLE không đúng phiên bản.");return;}reset();});}
        @Override public void onCharacteristicWrite(BluetoothGatt g,BluetoothGattCharacteristic c,int status){h.post(()->{if(g!=gatt||req==null)return;if(status!=0){fail("PC từ chối gói BLE: "+status);return;}if(stage==1){stage=2;read();}else if(stage==3){if(offset<wire.length)writeNext();else{stage=4;output=new ByteArrayOutputStream();read();}}});}
        @Override public void onCharacteristicRead(BluetoothGatt g,BluetoothGattCharacteristic c,int status){byte[] v=c.getValue();byte[] b=v==null?null:v.clone();h.post(()->received(g,b,status));}
        @Override public void onCharacteristicRead(BluetoothGatt g,BluetoothGattCharacteristic c,byte[] v,int status){byte[] b=v.clone();h.post(()->received(g,b,status));}
    };
    void discover(BluetoothGatt g){try{if(!g.discoverServices())fail("Không đọc được dịch vụ BLE.");}catch(Exception e){fail("Không đọc được dịch vụ BLE.");}}
    void reset(){stage=1;write(new byte[]{(byte)128});}
    void write(byte[] b){try{rx.setWriteType(BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT);rx.setValue(b);if(!gatt.writeCharacteristic(rx))fail("Không gửi được Bluetooth.");}catch(Exception e){fail("Không gửi được Bluetooth.");}}
    void read(){try{if(!gatt.readCharacteristic(tx))fail("Không đọc được Bluetooth.");}catch(Exception e){fail("Không đọc được Bluetooth.");}}
    void writeNext(){int n=Math.min(Math.max(1,Math.min(180,mtu-4)),wire.length-offset);byte[] b=new byte[n+1];b[0]=(byte)((offset==0?1:0)|(offset+n==wire.length?2:0));System.arraycopy(wire,offset,b,1,n);offset+=n;write(b);}
    void received(BluetoothGatt g,byte[] b,int status){if(g!=gatt||req==null)return;try{
        if(status!=0||b==null||b.length<1)throw new Exception("Không đọc được phản hồi BLE.");
        if(stage==2){if(b[0]!=3||b.length!=17)throw new Exception("Challenge BLE không hợp lệ.");challenge=Arrays.copyOfRange(b,1,17);JSONObject plain=new JSONObject();plain.put("path",req.getString("path"));plain.put("token",req.optString("token"));plain.put("body",req.opt("body"));wire=seal((byte)1,plain.toString().getBytes(StandardCharsets.UTF_8));offset=0;stage=3;writeNext();return;}
        if(stage!=4)throw new Exception("Sai thứ tự BLE.");if(b[0]==0&&b.length==1){h.postDelayed(()->{if(req!=null&&stage==4)read();},80);return;}if(b[0]!=1&&b[0]!=2)throw new Exception("QR BLE bị từ chối hoặc PC chưa chạy.");if(output.size()+b.length-1>65536)throw new Exception("Phản hồi BLE quá lớn.");output.write(b,1,b.length-1);if(b[0]==1){read();return;}JSONObject q=new JSONObject(new String(open((byte)2,output.toByteArray()),StandardCharsets.UTF_8));finish(q.getInt("status"),q.getJSONObject("payload"));
    }catch(Exception e){fail(e.getMessage());}}
    static byte[] hash(String s)throws Exception{return MessageDigest.getInstance("SHA-256").digest(s.getBytes(StandardCharsets.UTF_8));}
    static UUID serviceId(String k)throws Exception{byte[] b=hash("KLIMAT-BLE-ID:"+k);java.nio.ByteBuffer bb=java.nio.ByteBuffer.wrap(b);return new UUID(bb.getLong(),bb.getLong());}
    byte[] mac(byte d,byte[] p)throws Exception{Mac m=Mac.getInstance("HmacSHA256");m.init(new SecretKeySpec(hash("KLIMAT-BLE-MAC:"+key),"HmacSHA256"));m.update(d);m.update(challenge);return m.doFinal(p);}
    byte[] seal(byte d,byte[] plain)throws Exception{byte[] iv=new byte[16];new SecureRandom().nextBytes(iv);Cipher c=Cipher.getInstance("AES/CBC/PKCS5Padding");c.init(Cipher.ENCRYPT_MODE,new SecretKeySpec(hash("KLIMAT-BLE-ENC:"+key),"AES"),new IvParameterSpec(iv));byte[] enc=c.doFinal(plain);ByteArrayOutputStream out=new ByteArrayOutputStream();out.write(iv);out.write(enc);byte[] p=out.toByteArray();out.write(mac(d,p));return out.toByteArray();}
    byte[] open(byte d,byte[] wire)throws Exception{if(wire.length<64||(wire.length-48)%16!=0)throw new Exception("Gói BLE không hợp lệ.");byte[] p=Arrays.copyOf(wire,wire.length-32);if(!MessageDigest.isEqual(Arrays.copyOfRange(wire,p.length,wire.length),mac(d,p)))throw new Exception("Xác thực Bluetooth thất bại.");Cipher c=Cipher.getInstance("AES/CBC/PKCS5Padding");c.init(Cipher.DECRYPT_MODE,new SecretKeySpec(hash("KLIMAT-BLE-ENC:"+key),"AES"),new IvParameterSpec(Arrays.copyOf(p,16)));return c.doFinal(Arrays.copyOfRange(p,16,p.length));}
}
