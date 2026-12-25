#import <AppKit/AppKit.h>
#import <AVFoundation/AVFoundation.h>

// A shared mixer avoids reopening audio devices every time the player changes rifles.
static AVAudioEngine *engine;
static dispatch_queue_t playback;
static AVAudioPCMBuffer *silence;
static AVAudioPlayerNode *voices[8];
static unsigned int nextVoice;
static AVAudioFormat *format;

static BOOL startAudio(void) {
    if (engine == nil) {
        playback = dispatch_queue_create("AimForge.Playback",
            dispatch_queue_attr_make_with_qos_class(DISPATCH_QUEUE_SERIAL, QOS_CLASS_USER_INTERACTIVE, 0));
        engine = [AVAudioEngine new];
        format = [[AVAudioFormat alloc] initStandardFormatWithSampleRate:44100 channels:1];
        for (int i = 0; i < 8; ++i) {
            voices[i] = [AVAudioPlayerNode new];
            [engine attachNode:voices[i]];
            [engine connect:voices[i] to:engine.mainMixerNode format:format];
        }
        if ([NSProcessInfo.processInfo.arguments containsObject:@"--smoke-test"])
            engine.mainMixerNode.outputVolume = 0;
        silence = [[AVAudioPCMBuffer alloc] initWithPCMFormat:format frameCapacity:1];
        silence.frameLength = 1;
        silence.floatChannelData[0][0] = 0;
        [engine prepare];
    }
    if (engine.running) return YES;
    if (![engine startAndReturnError:nil]) return NO;
    for (int i=0; i<8; ++i) [voices[i] play];
    return YES;
}

void *af_pcm(const int16_t *samples, int count) {
    @autoreleasepool {
        if (!startAudio()) return NULL;
        AVAudioPCMBuffer *buffer = [[AVAudioPCMBuffer alloc] initWithPCMFormat:format frameCapacity:count];
        buffer.frameLength = count;
        float *mono = buffer.floatChannelData[0];
        for (int i=0; i<count; i++) mono[i] = samples[i] / 32768.0f;
        return (__bridge_retained void *)buffer;
    }
}

void af_silence(void) {
    if (!playback) return;
    dispatch_async(playback, ^{
        for (int i=0; i<8; i++)
            [voices[i] scheduleBuffer:silence atTime:nil options:AVAudioPlayerNodeBufferInterrupts completionHandler:nil];
    });
}

void *af_load(const void *bytes, int size) {
    @autoreleasepool {
        NSData *data = [NSData dataWithBytes:bytes length:size];
        AVAudioPlayer *player = [[AVAudioPlayer alloc] initWithData:data error:nil];
        if (![player prepareToPlay]) return NULL;
        return (__bridge_retained void *)player;
    }
}

void af_play(void *handle) {
    @autoreleasepool {
        id sound = (__bridge id)handle;
        if ([sound isKindOfClass:AVAudioPCMBuffer.class]) {
            if (!startAudio()) return;
            dispatch_async(playback, ^{
                AVAudioPlayerNode *node = voices[nextVoice++ % 8];
                [node scheduleBuffer:sound atTime:nil options:AVAudioPlayerNodeBufferInterrupts completionHandler:nil];
            });
            return;
        }
        AVAudioPlayer *player = sound;
        player.currentTime = 0;
        [player play];
    }
}

void af_stop(void *handle) {
    id sound = (__bridge id)handle;
    if ([sound isKindOfClass:AVAudioPlayer.class]) [(AVAudioPlayer *)sound pause];
}

void af_free(void *handle) {
    id sound = (__bridge_transfer id)handle;
    if ([sound isKindOfClass:AVAudioPlayer.class]) [(AVAudioPlayer *)sound stop];
}

unsigned char *af_label(const char *utf8, int title, int *w, int *h) {
    @autoreleasepool {
        NSString *s = [NSString stringWithUTF8String:utf8];
        NSFont *font = [NSFont systemFontOfSize:title ? 32 : 20
                                        weight:title ? NSFontWeightBold : NSFontWeightRegular];
        NSDictionary *attrs = @{ NSFontAttributeName:font, NSForegroundColorAttributeName:NSColor.whiteColor };
        NSSize size = [s sizeWithAttributes:attrs];
        *w = ceil(size.width) + 2;
        *h = ceil(size.height) + 2;
        unsigned char *pixels = calloc(*w * *h, 4);
        CGColorSpaceRef space = CGColorSpaceCreateDeviceRGB();
        CGContextRef ctx = CGBitmapContextCreate(pixels,*w,*h,8,*w*4,space,(CGBitmapInfo)kCGImageAlphaPremultipliedLast);
        CGColorSpaceRelease(space);
        [NSGraphicsContext saveGraphicsState];
        NSGraphicsContext.currentContext = [NSGraphicsContext graphicsContextWithCGContext:ctx flipped:NO];
        [s drawAtPoint:NSMakePoint(1,1) withAttributes:attrs];
        [NSGraphicsContext restoreGraphicsState];
        CGContextRelease(ctx);
        for (int i=0; i<*w * *h; i++) memset(pixels+4*i,255,3);
        return pixels;
    }
}

void af_release_label(void *pixels) { free(pixels); }
