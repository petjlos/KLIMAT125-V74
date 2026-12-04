#import <UIKit/UIKit.h>
#import <WebKit/WebKit.h>
#import <AVFoundation/AVFoundation.h>
#import <PhotosUI/PhotosUI.h>
#import <Vision/Vision.h>
#import <ImageIO/ImageIO.h>
@interface Root : UIViewController <WKNavigationDelegate, WKScriptMessageHandler, PHPickerViewControllerDelegate, NSURLSessionTaskDelegate>
- (BOOL)handleShortcutCallback:(NSURL *)url;
@end
@implementation Root { WKWebView *_web; NSString *_scanNonce; AVAudioPlayer *_alarm; BOOL _alarmRequested; NSURLSession *_net; }
- (void)syncAlarm { BOOL play=_alarmRequested && UIApplication.sharedApplication.applicationState==UIApplicationStateActive; if(!play){[_alarm stop];_alarm.currentTime=0;return;} if(_alarm.isPlaying)return; NSError *error=nil; AVAudioSession *session=AVAudioSession.sharedInstance; [session setCategory:AVAudioSessionCategoryPlayback error:&error]; [session setActive:YES error:&error]; if(!_alarm){NSURL *u=[[NSBundle mainBundle] URLForResource:@"alarm" withExtension:@"wav"]; if(u)_alarm=[[AVAudioPlayer alloc] initWithContentsOfURL:u error:&error]; _alarm.numberOfLoops=-1;} [_alarm play]; }
- (void)alarmLifecycle:(NSNotification *)note { if([note.name isEqualToString:UIApplicationWillResignActiveNotification]){[_alarm stop];_alarm.currentTime=0;}else [self syncAlarm]; }
static BOOL lanHost(NSString *host) {
    if(![host isKindOfClass:NSString.class])return NO;
    NSArray *parts=[host componentsSeparatedByString:@"."];if(parts.count!=4)return NO;
    int ip[4];for(int i=0;i<4;i++){NSString *p=parts[i];if(p.length<1||p.length>3||[p rangeOfCharacterFromSet:[[NSCharacterSet characterSetWithCharactersInString:@"0123456789"] invertedSet]].location!=NSNotFound)return NO;ip[i]=p.intValue;if(ip[i]>255)return NO;}
    return ip[0]==10||(ip[0]==172&&ip[1]>=16&&ip[1]<=31)||(ip[0]==192&&ip[1]==168)||(ip[0]==100&&ip[1]>=64&&ip[1]<=127)||(ip[0]==169&&ip[1]==254);
}
- (void)netResult:(NSNumber *)ident status:(NSInteger)status payload:(NSDictionary *)payload {
    NSData *data=[NSJSONSerialization dataWithJSONObject:@[ident,@(status),payload] options:0 error:nil];
    NSString *json=[[NSString alloc]initWithData:data encoding:NSUTF8StringEncoding];if(json)dispatch_async(dispatch_get_main_queue(),^{[self->_web evaluateJavaScript:[NSString stringWithFormat:@"window.klimatNetResult.apply(null,%@)",json] completionHandler:nil];});
}
- (void)netRequest:(NSDictionary *)q {
    NSNumber *ident=q[@"id"];if(![ident isKindOfClass:NSNumber.class])return;
    NSString *host=q[@"host"],*path=q[@"path"],*token=q[@"token"];id body=q[@"body"];
    if(!lanHost(host)||![@[@"/api/pair",@"/api/state",@"/api/command"] containsObject:path]||![token isKindOfClass:NSString.class]||token.length>256){[self netResult:ident status:400 payload:@{@"error":@"Địa chỉ hoặc yêu cầu LAN không hợp lệ."}];return;}
    BOOL get=[path isEqualToString:@"/api/state"];if(!get&&![body isKindOfClass:NSDictionary.class]){[self netResult:ident status:400 payload:@{@"error":@"Thiếu dữ liệu yêu cầu."}];return;}
    NSURL *url=[NSURL URLWithString:[NSString stringWithFormat:@"http://%@:8765%@",host,path]];NSMutableURLRequest *req=[NSMutableURLRequest requestWithURL:url cachePolicy:NSURLRequestReloadIgnoringLocalCacheData timeoutInterval:5];req.HTTPMethod=get?@"GET":@"POST";[req setValue:@"application/json" forHTTPHeaderField:@"Content-Type"];[req setValue:token forHTTPHeaderField:@"X-Klimat-Token"];if(!get)req.HTTPBody=[NSJSONSerialization dataWithJSONObject:body options:0 error:nil];
    [[_net dataTaskWithRequest:req completionHandler:^(NSData *data,NSURLResponse *response,NSError *error){
        if(error){[self netResult:ident status:0 payload:@{@"error":@"Không kết nối được PC. Kiểm tra cùng Wi-Fi, quyền Mạng cục bộ và START.bat."}];return;}
        NSInteger status=[(NSHTTPURLResponse *)response statusCode];id obj=data.length>0&&data.length<1048576?[NSJSONSerialization JSONObjectWithData:data options:0 error:nil]:nil;
        [self netResult:ident status:status payload:[obj isKindOfClass:NSDictionary.class]?obj:@{@"error":@"Phản hồi PC không hợp lệ."}];
    }] resume];
}
- (void)URLSession:(NSURLSession *)session task:(NSURLSessionTask *)task willPerformHTTPRedirection:(NSHTTPURLResponse *)response newRequest:(NSURLRequest *)request completionHandler:(void (^)(NSURLRequest *))completionHandler {completionHandler(nil);}
- (void)userContentController:(WKUserContentController *)controller didReceiveScriptMessage:(WKScriptMessage *)message {
    if(!message.frameInfo.mainFrame)return;
    if([message.name isEqualToString:@"klimatNet"]&&[message.body isKindOfClass:NSDictionary.class]){[self netRequest:message.body];return;}
    if([message.name isEqualToString:@"klimatAlarm"]&&[message.body isKindOfClass:NSNumber.class]){_alarmRequested=[message.body boolValue];[self syncAlarm];}
}
- (void)viewDidLoad { [super viewDidLoad]; self.view.backgroundColor=UIColor.blackColor; WKWebViewConfiguration *c=[WKWebViewConfiguration new]; [c.userContentController addScriptMessageHandler:self name:@"klimatAlarm"];[c.userContentController addScriptMessageHandler:self name:@"klimatNet"];NSURLSessionConfiguration *netcfg=NSURLSessionConfiguration.ephemeralSessionConfiguration;netcfg.timeoutIntervalForRequest=5;netcfg.timeoutIntervalForResource=7;netcfg.HTTPCookieStorage=nil;_net=[NSURLSession sessionWithConfiguration:netcfg delegate:self delegateQueue:nil]; [NSNotificationCenter.defaultCenter addObserver:self selector:@selector(alarmLifecycle:) name:UIApplicationWillResignActiveNotification object:nil]; [NSNotificationCenter.defaultCenter addObserver:self selector:@selector(alarmLifecycle:) name:UIApplicationDidBecomeActiveNotification object:nil]; _web=[[WKWebView alloc] initWithFrame:CGRectZero configuration:c]; _web.navigationDelegate=self; _web.translatesAutoresizingMaskIntoConstraints=NO; [self.view addSubview:_web]; UILayoutGuide *g=self.view.safeAreaLayoutGuide; [NSLayoutConstraint activateConstraints:@[[_web.topAnchor constraintEqualToAnchor:g.topAnchor],[_web.bottomAnchor constraintEqualToAnchor:g.bottomAnchor],[_web.leadingAnchor constraintEqualToAnchor:g.leadingAnchor],[_web.trailingAnchor constraintEqualToAnchor:g.trailingAnchor]]]; NSURL *u=[[NSBundle mainBundle] URLForResource:@"index" withExtension:@"html"]; NSString *html=[NSString stringWithContentsOfURL:u encoding:NSUTF8StringEncoding error:nil]; [_web loadHTMLString:html baseURL:[NSURL URLWithString:@"https://klimat.invalid/"]]; }
- (void)notice:(NSString *)message {
    UIAlertController *alert=[UIAlertController alertControllerWithTitle:@"KLIMAT QR" message:message preferredStyle:UIAlertControllerStyleAlert];
    [alert addAction:[UIAlertAction actionWithTitle:@"OK" style:UIAlertActionStyleDefault handler:nil]];
    if (self.view.window && !self.presentedViewController) [self presentViewController:alert animated:YES completion:nil];
}
- (void)scanWithShortcuts {
    _scanNonce=NSUUID.UUID.UUIDString;
    NSURLComponents *c=[NSURLComponents componentsWithString:@"shortcuts://x-callback-url/run-shortcut"];
    c.queryItems=@[[NSURLQueryItem queryItemWithName:@"name" value:@"KLIMAT QR"],
        [NSURLQueryItem queryItemWithName:@"x-success" value:[@"klimat125://qr/success?nonce=" stringByAppendingString:_scanNonce]],
        [NSURLQueryItem queryItemWithName:@"x-cancel" value:[@"klimat125://qr/cancel?nonce=" stringByAppendingString:_scanNonce]],
        [NSURLQueryItem queryItemWithName:@"x-error" value:[@"klimat125://qr/error?nonce=" stringByAppendingString:_scanNonce]]];
    // NSURLComponents leaves '+' unescaped; our fixed callback inputs contain none.
    [[UIApplication sharedApplication] openURL:c.URL options:@{} completionHandler:^(BOOL ok){
        if(!ok){self->_scanNonce=nil; [self notice:@"Không mở được Phím tắt. Cài ứng dụng Phím tắt của Apple, tạo KLIMAT QR hoặc chọn QUÉT QR TỪ ẢNH."];}
    }];
}
- (BOOL)handleShortcutCallback:(NSURL *)url {
    if(![url.scheme isEqualToString:@"klimat125"]||![url.host isEqualToString:@"qr"]) return NO;
    NSURLComponents *c=[NSURLComponents componentsWithURL:url resolvingAgainstBaseURL:NO];
    NSString *nonce=nil,*result=nil;
    for(NSURLQueryItem *q in c.queryItems){if([q.name isEqualToString:@"nonce"]) nonce=q.value; if([q.name isEqualToString:@"result"]) result=q.value;}
    if(!_scanNonce||![_scanNonce isEqualToString:nonce]) return NO;
    _scanNonce=nil;
    if([url.path isEqualToString:@"/cancel"]) return YES;
    if(![url.path isEqualToString:@"/success"]||result.length==0||result.length>4096){
        dispatch_async(dispatch_get_main_queue(),^{[self notice:@"Không nhận được QR. Trong KLIMAT QR, dùng Quét mã QR → Dừng và xuất kết quả (hoặc để tác vụ quét cuối cùng). Không dùng Mở URL. Có thể chọn ảnh thay thế."];});return YES;
    }
    NSData *data=[NSJSONSerialization dataWithJSONObject:@[result] options:0 error:nil];
    NSString *json=[[NSString alloc] initWithData:data encoding:NSUTF8StringEncoding];
    if(json) [_web evaluateJavaScript:[NSString stringWithFormat:@"window.klimatScanned.apply(null,%@)",json] completionHandler:^(id value,NSError *error){if(error||![value isKindOfClass:NSNumber.class]||![value boolValue]) [self notice:@"QR không hợp lệ hoặc không phải mã kết nối PC KLIMAT V6.8."];}];
    return YES;
}
- (void)pickQRPhoto {
    PHPickerConfiguration *config=[[PHPickerConfiguration alloc] init];config.filter=PHPickerFilter.imagesFilter;config.selectionLimit=1;PHPickerViewController *picker=[[PHPickerViewController alloc]initWithConfiguration:config];picker.delegate=self;[self presentViewController:picker animated:YES completion:nil];
}
- (void)picker:(PHPickerViewController *)picker didFinishPicking:(NSArray<PHPickerResult *> *)results {
    [picker dismissViewControllerAnimated:YES completion:nil];NSItemProvider *provider=results.firstObject.itemProvider;if(!provider)return;
    [provider loadObjectOfClass:UIImage.class completionHandler:^(id<NSItemProviderReading> object,NSError *error){
        NSMutableArray *values=[NSMutableArray array];UIImage *image=[(id)object isKindOfClass:UIImage.class]?(UIImage *)object:nil;
        if(image){
            // Normalize EXIF orientation and bound working size before Vision.
            CGFloat scale=MIN(1.0,2400.0/MAX(image.size.width,image.size.height));CGSize size=CGSizeMake(MAX(1,image.size.width*scale),MAX(1,image.size.height*scale));
            UIGraphicsImageRendererFormat *format=[UIGraphicsImageRendererFormat defaultFormat];format.scale=1;UIGraphicsImageRenderer *renderer=[[UIGraphicsImageRenderer alloc] initWithSize:size format:format];UIImage *upright=[renderer imageWithActions:^(UIGraphicsImageRendererContext *ctx){[image drawInRect:(CGRect){CGPointZero,size}];}];
            VNDetectBarcodesRequest *request=[VNDetectBarcodesRequest new];request.symbologies=@[VNBarcodeSymbologyQR];VNImageRequestHandler *handler=[[VNImageRequestHandler alloc]initWithCGImage:upright.CGImage options:@{}];
            if([handler performRequests:@[request] error:nil])for(VNBarcodeObservation *ob in request.results){if(ob.payloadStringValue.length&&ob.payloadStringValue.length<4096)[values addObject:ob.payloadStringValue];}
        }
        NSData *data=[NSJSONSerialization dataWithJSONObject:@[values] options:0 error:nil];NSString *json=[[NSString alloc]initWithData:data encoding:NSUTF8StringEncoding];dispatch_async(dispatch_get_main_queue(),^{if(json)[self->_web evaluateJavaScript:[NSString stringWithFormat:@"window.klimatPhotoResults.apply(null,%@)",json] completionHandler:nil];});
    }];
}
- (void)webView:(WKWebView*)w decidePolicyForNavigationAction:(WKNavigationAction*)a decisionHandler:(void (^)(WKNavigationActionPolicy))done {
    NSURL *u=a.request.URL;
    if([u.scheme isEqualToString:@"klimat-scan"]){done(WKNavigationActionPolicyCancel);if([u.host isEqualToString:@"scan"])[self scanWithShortcuts];else if([u.host isEqualToString:@"photo"])[self pickQRPhoto];return;}
    if([u.absoluteString isEqualToString:@"about:blank"]||[u.host isEqualToString:@"klimat.invalid"]){done(WKNavigationActionPolicyAllow);return;}
    done(WKNavigationActionPolicyCancel);
}
@end
@interface AppDelegate : UIResponder <UIApplicationDelegate>
@property(strong,nonatomic) UIWindow *window;
@end
@implementation AppDelegate
- (BOOL)application:(UIApplication*)app didFinishLaunchingWithOptions:(NSDictionary*)opts {self.window=[[UIWindow alloc] initWithFrame:UIScreen.mainScreen.bounds];self.window.rootViewController=[Root new];[self.window makeKeyAndVisible];return YES;}
- (BOOL)application:(UIApplication *)app openURL:(NSURL *)url options:(NSDictionary<UIApplicationOpenURLOptionsKey,id> *)options { return [(Root *)self.window.rootViewController handleShortcutCallback:url]; }
@end
int main(int argc,char *argv[]){@autoreleasepool{return UIApplicationMain(argc,argv,nil,NSStringFromClass([AppDelegate class]));}}
