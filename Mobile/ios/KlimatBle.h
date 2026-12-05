#import <Foundation/Foundation.h>
#import <CoreBluetooth/CoreBluetooth.h>
@interface KlimatBle : NSObject <CBCentralManagerDelegate,CBPeripheralDelegate>
- (void)request:(NSDictionary *)request completion:(void (^)(NSInteger,NSDictionary *))completion;
- (void)close;
@end
