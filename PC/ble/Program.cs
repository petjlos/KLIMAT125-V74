using System.Collections.Concurrent;
using System.Diagnostics;
using System.Net.Http;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Windows.Devices.Bluetooth;
using Windows.Devices.Bluetooth.GenericAttributeProfile;
using Windows.Storage.Streams;

// One encrypted request at a time per GATT peer. No physical equipment access.
class Program {
    static readonly Guid RxId = Guid.Parse("a3125001-6b17-4a50-9e52-ec864ecad001"), TxId = Guid.Parse("a3125002-6b17-4a50-9e52-ec864ecad001");
    static readonly HttpClient Http = new(new HttpClientHandler { UseProxy=false, AllowAutoRedirect=false }) { Timeout=TimeSpan.FromSeconds(5) };
    static readonly ConcurrentDictionary<string,Peer> Peers=new();
    static string PairFile="", Key="";
    static GattServiceProvider? Provider;
    sealed class Peer {
        public byte[] Challenge=RandomNumberGenerator.GetBytes(16);
        public MemoryStream Input=new(); public byte[]? Output;
        public int Cursor; public bool Processing, Failed, Started, HasChallenge=true;
        public long Generation; public DateTime Last=DateTime.UtcNow;
        public void Reset(){Challenge=RandomNumberGenerator.GetBytes(16);Input.SetLength(0);Output=null;Cursor=0;Processing=false;Failed=false;Started=false;HasChallenge=true;Generation++;}
    }
    static byte[] Hash(string s)=>SHA256.HashData(Encoding.UTF8.GetBytes(s));
    static Guid ServiceId(string key)=>Guid.ParseExact(Convert.ToHexString(Hash("KLIMAT-BLE-ID:"+key))[..32],"N");
    static byte[] Mac(byte direction, byte[] challenge, byte[] packet, string key)=>HMACSHA256.HashData(Hash("KLIMAT-BLE-MAC:"+key),new[]{direction}.Concat(challenge).Concat(packet).ToArray());
    static byte[] Seal(byte direction,byte[] challenge,byte[] plain,string key){using var aes=Aes.Create();aes.Key=Hash("KLIMAT-BLE-ENC:"+key);aes.GenerateIV();var p=aes.IV.Concat(aes.EncryptCbc(plain,aes.IV,PaddingMode.PKCS7)).ToArray();return p.Concat(Mac(direction,challenge,p,key)).ToArray();}
    static byte[] Open(byte direction,byte[] challenge,byte[] wire,string key){if(wire.Length<64||(wire.Length-48)%16!=0)throw new Exception("packet");var p=wire[..^32];if(!CryptographicOperations.FixedTimeEquals(wire[^32..],Mac(direction,challenge,p,key)))throw new Exception("auth");using var aes=Aes.Create();aes.Key=Hash("KLIMAT-BLE-ENC:"+key);return aes.DecryptCbc(p[16..],p[..16],PaddingMode.PKCS7);}
    static string ReadKey(){using var doc=JsonDocument.Parse(File.ReadAllText(PairFile));return doc.RootElement.GetProperty("control").GetString()!;}
    static Peer? GetPeer(GattSession session){var id=session.DeviceId.Id; if(!Peers.ContainsKey(id)&&Peers.Count>=32)return null;return Peers.GetOrAdd(id,_=>new Peer());}
    static IBuffer Buffer(byte[] data){using var w=new DataWriter();w.WriteBytes(data);return w.DetachBuffer();}
    static async Task<byte[]> Forward(byte[] plain,string key){
        using var doc=JsonDocument.Parse(plain);var q=doc.RootElement;
        string path=q.GetProperty("path").GetString()??"",token=q.GetProperty("token").GetString()??"";
        if(path is not ("/api/pair" or "/api/state" or "/api/command")||token.Length>256)throw new Exception("path");
        using var req=new HttpRequestMessage(path=="/api/state"?HttpMethod.Get:HttpMethod.Post,"http://127.0.0.1:8765"+path);
        req.Headers.Add("X-Klimat-BLE",key);req.Headers.Add("X-Klimat-Token",token);
        if(path!="/api/state")req.Content=new StringContent(q.GetProperty("body").GetRawText(),Encoding.UTF8,"application/json");
        using var res=await Http.SendAsync(req); var raw=await res.Content.ReadAsByteArrayAsync(); if(raw.Length>64000)throw new Exception("response too large");
        using var payload=JsonDocument.Parse(raw);return JsonSerializer.SerializeToUtf8Bytes(new{status=(int)res.StatusCode,payload=payload.RootElement});
    }
    static async void OnWrite(GattLocalCharacteristic _,GattWriteRequestedEventArgs args){
        var def=args.GetDeferral();try{var r=await args.GetRequestAsync();if(r==null)return;if(r.Offset!=0){r.RespondWithProtocolError(0x07);return;}var p=GetPeer(args.Session);if(p==null){r.RespondWithProtocolError(0x11);return;}
            using var rd=DataReader.FromBuffer(r.Value);var b=new byte[(int)rd.UnconsumedBufferLength];rd.ReadBytes(b);
            byte[]? packet=null,challenge=null;long generation=0;string key=Key;
            lock(p){p.Last=DateTime.UtcNow;if(b.Length==1&&b[0]==128){p.Reset();r.Respond();return;}
                if(b.Length<2||b.Length>512||b[0]>3||b[0]==0&& !p.Started||p.Processing||!p.HasChallenge){r.RespondWithProtocolError(0x80);return;}
                if((b[0]&1)!=0){p.Input.SetLength(0);p.Started=true;}
                if(!p.Started||p.Input.Length+b.Length-1>12000){r.RespondWithProtocolError(0x80);return;}
                p.Input.Write(b,1,b.Length-1);if((b[0]&2)!=0){packet=p.Input.ToArray();challenge=p.Challenge.ToArray();p.HasChallenge=false;p.Processing=true;p.Started=false;generation=p.Generation;}
            }r.Respond();
            if(packet!=null&&challenge!=null){byte[]? output=null;try{if(ReadKey()!=key)throw new Exception("revoked");var plain=Open(1,challenge,packet,key);var response=await Forward(plain,key);output=Seal(2,challenge,response,key);}catch{ }
                lock(p){if(p.Generation==generation){p.Output=output;p.Cursor=0;p.Failed=output==null;p.Processing=false;}}
            }
        }catch(Exception e){Console.WriteLine("BLE write: "+e.Message);}finally{def.Complete();}
    }
    static async void OnRead(GattLocalCharacteristic _,GattReadRequestedEventArgs args){var def=args.GetDeferral();try{var r=await args.GetRequestAsync();if(r==null)return;if(r.Offset!=0){r.RespondWithProtocolError(0x07);return;}var p=GetPeer(args.Session);if(p==null){r.RespondWithProtocolError(0x11);return;}
        byte[] b;lock(p){p.Last=DateTime.UtcNow;if(p.HasChallenge)b=new byte[]{3}.Concat(p.Challenge).ToArray();else if(p.Processing)b=new byte[]{0};else if(p.Failed||p.Output==null)b=new byte[]{4};else{int n=Math.Min(p.Output.Length-p.Cursor,Math.Max(1,Math.Min(180,(int)args.Session.MaxPduSize-3)));bool end=p.Cursor+n==p.Output.Length;b=new byte[n+1];b[0]=(byte)(end?2:1);Array.Copy(p.Output,p.Cursor,b,1,n);p.Cursor+=n;if(end){p.Output=null;p.Failed=true;}}}r.RespondWithValue(Buffer(b));
    }catch(Exception e){Console.WriteLine("BLE read: "+e.Message);}finally{def.Complete();}}
    static async Task Start(string key){Provider?.StopAdvertising();Provider=null;Peers.Clear();Key=key;var res=await GattServiceProvider.CreateAsync(ServiceId(key));if(res.Error!=BluetoothError.Success)throw new Exception("GattServiceProvider: "+res.Error);Provider=res.ServiceProvider;
        var rx=await Provider.Service.CreateCharacteristicAsync(RxId,new GattLocalCharacteristicParameters{CharacteristicProperties=GattCharacteristicProperties.Write,WriteProtectionLevel=GattProtectionLevel.Plain});
        var tx=await Provider.Service.CreateCharacteristicAsync(TxId,new GattLocalCharacteristicParameters{CharacteristicProperties=GattCharacteristicProperties.Read,ReadProtectionLevel=GattProtectionLevel.Plain});
        if(rx.Error!=BluetoothError.Success||tx.Error!=BluetoothError.Success)throw new Exception("Không tạo được characteristic");rx.Characteristic.WriteRequested+=OnWrite;tx.Characteristic.ReadRequested+=OnRead;
        Provider.AdvertisementStatusChanged+=(s,e)=>Console.WriteLine("BLE advertising: "+e.Status);Provider.StartAdvertising(new GattServiceProviderAdvertisingParameters{IsConnectable=true,IsDiscoverable=true});Console.WriteLine("KLIMAT BLE service: "+ServiceId(key));
    }
    static async Task<int> Main(string[] args){if(args.Length<1||args.Length>2)return 2;PairFile=Path.GetFullPath(args[0]);try{var a=await BluetoothAdapter.GetDefaultAsync();if(a==null||!a.IsLowEnergySupported||!a.IsPeripheralRoleSupported)throw new Exception("Card không hỗ trợ BLE peripheral.");
        using var cancel=new CancellationTokenSource();Console.CancelKeyPress+=(s,e)=>{e.Cancel=true;cancel.Cancel();};while(!cancel.IsCancellationRequested){if(args.Length==2){try{using var parent=Process.GetProcessById(int.Parse(args[1]));if(parent.HasExited)break;}catch(ArgumentException){break;}}try{if(File.Exists(PairFile)){var key=ReadKey();if(Provider==null||key!=Key||Provider.AdvertisementStatus==GattServiceProviderAdvertisementStatus.Aborted||Provider.AdvertisementStatus==GattServiceProviderAdvertisementStatus.Stopped)await Start(key);}foreach(var p in Peers)if(DateTime.UtcNow-p.Value.Last>TimeSpan.FromMinutes(2))Peers.TryRemove(p.Key,out _);}catch(Exception e){Provider?.StopAdvertising();Provider=null;Console.WriteLine("BLE: "+e.Message);}await Task.Delay(1500,cancel.Token);}return 0;
    }catch(OperationCanceledException){return 0;}catch(Exception e){Console.WriteLine(e);return 1;}finally{Provider?.StopAdvertising();}}
}
