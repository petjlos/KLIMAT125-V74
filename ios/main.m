#import <UIKit/UIKit.h>
#import <WebKit/WebKit.h>
@interface Root : UIViewController <WKNavigationDelegate>
- (BOOL)handleShortcutCallback:(NSURL *)url;
@end
@implementation Root { WKWebView *_web; NSString *_scanNonce; }
- (void)viewDidLoad { [super viewDidLoad]; self.view.backgroundColor=UIColor.blackColor; WKWebViewConfiguration *c=[WKWebViewConfiguration new]; _web=[[WKWebView alloc] initWithFrame:CGRectZero configuration:c]; _web.navigationDelegate=self; _web.translatesAutoresizingMaskIntoConstraints=NO; [self.view addSubview:_web]; UILayoutGuide *g=self.view.safeAreaLayoutGuide; [NSLayoutConstraint activateConstraints:@[[_web.topAnchor constraintEqualToAnchor:g.topAnchor],[_web.bottomAnchor constraintEqualToAnchor:g.bottomAnchor],[_web.leadingAnchor constraintEqualToAnchor:g.leadingAnchor],[_web.trailingAnchor constraintEqualToAnchor:g.trailingAnchor]]]; NSURL *u=[[NSBundle mainBundle] URLForResource:@"index" withExtension:@"html"]; NSString *html=[NSString stringWithContentsOfURL:u encoding:NSUTF8StringEncoding error:nil]; [_web loadHTMLString:html baseURL:[NSURL URLWithString:@"https://klimat.invalid/"]]; }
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
    if(json) [_web evaluateJavaScript:[NSString stringWithFormat:@"window.klimatScanned.apply(null,%@)",json] completionHandler:^(id value,NSError *error){if(error||![value boolValue]) [self notice:@"QR không hợp lệ hoặc không phải mã kết nối PC KLIMAT V6.8."];}];
    return YES;
}
- (void)webView:(WKWebView*)w decidePolicyForNavigationAction:(WKNavigationAction*)a decisionHandler:(void (^)(WKNavigationActionPolicy))done {
    NSURL *u=a.request.URL;
    if([u.scheme isEqualToString:@"klimat-scan"]&&[u.host isEqualToString:@"scan"]){done(WKNavigationActionPolicyCancel);[self scanWithShortcuts];return;}
    if([u.scheme isEqualToString:@"http"]&&u.port.intValue==8765&&[u.path isEqualToString:@"/mobile"]){done(WKNavigationActionPolicyCancel);[[UIApplication sharedApplication] openURL:u options:@{} completionHandler:nil];return;}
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
