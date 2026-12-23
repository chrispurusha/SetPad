// SetPad - reads a QR code from a picture with macOS's own reader and prints what it says
#import <CoreImage/CoreImage.h>
int main(int argc, char ** argv) {
    @autoreleasepool {
        CIImage * i = [CIImage imageWithContentsOfURL:[NSURL fileURLWithPath:@(argv[1])]];
        CIDetector * d = [CIDetector detectorOfType:CIDetectorTypeQRCode context:nil options:@{CIDetectorAccuracy: CIDetectorAccuracyHigh}];
        for (CIQRCodeFeature * f in [d featuresInImage:i]) printf("%s", f.messageString.UTF8String);
    }
    return 0;
}
