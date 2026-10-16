#import <AppKit/AppKit.h>
#import <AVFoundation/AVFoundation.h>
#import <Foundation/Foundation.h>
#import <dispatch/dispatch.h>
#include <stdlib.h>
#include <unistd.h>

// B-Boy Companion Objective-C host. No Swift standard library or target-specific Swift modules.
// Retain this responsible signed .app process for the lifetime of Python/Tk.
static void BBShowMessage(NSString *heading, NSString *body) {
    NSAlert *a = [[NSAlert alloc] init];
    a.messageText = heading;
    a.informativeText = body;
    a.alertStyle = NSAlertStyleWarning;
    [a addButtonWithTitle:@"OK"];
    [NSApp activateIgnoringOtherApps:YES];
    [a runModal];
}

static NSString *BBMicAccess(void) {
    AVAuthorizationStatus state = [AVCaptureDevice authorizationStatusForMediaType:AVMediaTypeAudio];
    if (state == AVAuthorizationStatusNotDetermined) {
        __block BOOL granted = NO;
        dispatch_semaphore_t finished = dispatch_semaphore_create(0);
        [AVCaptureDevice requestAccessForMediaType:AVMediaTypeAudio
                                  completionHandler:^(BOOL allow) {
            granted = allow;
            dispatch_semaphore_signal(finished);
        }];
        NSDate *deadline = [NSDate dateWithTimeIntervalSinceNow:120.0];
        BOOL completed = NO;
        while ([deadline timeIntervalSinceNow] > 0) {
            if (dispatch_semaphore_wait(finished, DISPATCH_TIME_NOW) == 0) {
                completed = YES;
                break;
            }
            [[NSRunLoop currentRunLoop] runMode:NSDefaultRunLoopMode
                                    beforeDate:[NSDate dateWithTimeIntervalSinceNow:0.1]];
        }
        if (!completed) return @"request timed out";
        return granted ? @"authorized" : @"denied";
    }
    if (state == AVAuthorizationStatusAuthorized) return @"authorized";
    if (state == AVAuthorizationStatusDenied) return @"denied";
    if (state == AVAuthorizationStatusRestricted) return @"restricted";
    return @"unknown";
}

static BOOL BBRun(NSString *path, NSArray<NSString *> *args,
                  NSDictionary<NSString *,NSString *> *env, NSString *working,
                  NSFileHandle *output, int *status) {
    NSTask *task = [[NSTask alloc] init];
    task.launchPath = path;
    task.arguments = args;
    task.environment = env;
    if (working) task.currentDirectoryPath = working;
    task.standardOutput = output ?: [NSFileHandle fileHandleWithNullDevice];
    task.standardError = output ?: [NSFileHandle fileHandleWithNullDevice];
    NSError *error = nil;
    if (![task launchAndReturnError:&error]) return NO;
    [task waitUntilExit];
    *status = task.terminationStatus;
    return YES;
}

int main(int argc, const char *argv[]) {
    @autoreleasepool {
        [NSApplication sharedApplication];
        [NSApp setActivationPolicy:NSApplicationActivationPolicyRegular];
        NSString *permission = BBMicAccess();
        if (![permission isEqualToString:@"authorized"]) {
            BBShowMessage(@"Microphone access required",
                          [NSString stringWithFormat:@"macOS reports microphone permission: %@. Open System Settings → Privacy & Security → Microphone, enable B-Boy Companion, then relaunch. Your EVO settings do not need to change.", permission]);
            return 3;
        }
        NSString *resources = [[NSBundle mainBundle] resourcePath];
        if (!resources.length) {
            BBShowMessage(@"Missing app files", @"Companion resources were not found in the installed app.");
            return 4;
        }
        NSArray<NSString *> *candidates = @[
            @"/Library/Frameworks/Python.framework/Versions/3.13/bin/python3.13",
            @"/Library/Frameworks/Python.framework/Versions/3.14/bin/python3.14",
            @"/Library/Frameworks/Python.framework/Versions/3.12/bin/python3.12",
            @"/opt/homebrew/bin/python3",
            @"/usr/local/bin/python3"
        ];
        NSMutableDictionary<NSString *,NSString *> *env = [[[NSProcessInfo processInfo] environment] mutableCopy];
        env[@"PYTHONPATH"] = resources;
        env[@"BBOY_NATIVE_MIC_STATUS"] = permission;
        NSString *chosen = nil;
        NSString *fallback = nil;
        NSString *midiFallback = nil;
        for (NSString *candidate in candidates) {
            if (access(candidate.fileSystemRepresentation, X_OK) != 0) continue;
            int rc = -1;
            if (!BBRun(candidate, @[@"-c", @"import tkinter; import _tkinter"], env,
                       resources, nil, &rc) || rc != 0) continue;
            if (!fallback) fallback = candidate;
            BOOL midiOK = BBRun(candidate,
                @[@"-c", @"import mido, rtmidi; mido.set_backend('mido.backends.rtmidi'); mido.get_input_names(); mido.get_output_names()"],
                env, resources, nil, &rc) && rc == 0;
            if (midiOK && !midiFallback) midiFallback = candidate;
            BOOL audioOK = BBRun(candidate, @[@"-c", @"import bboy_record; bboy_record.list_inputs()"],
                env, resources, nil, &rc) && rc == 0;
            if (midiOK && audioOK) {chosen = candidate; break;}
        }
        if (!chosen) chosen = midiFallback ?: fallback;
        if (!chosen) {
            BBShowMessage(@"Python unavailable", @"B-Boy Companion needs Python 3.12 or later with Tkinter. Your Python installations are unchanged.");
            return 5;
        }
        NSString *logDir = [NSHomeDirectory() stringByAppendingPathComponent:@"Library/Logs/B-Boy Companion"];
        [[NSFileManager defaultManager] createDirectoryAtPath:logDir
                                  withIntermediateDirectories:YES attributes:nil error:nil];
        NSString *logPath = [logDir stringByAppendingPathComponent:@"Companion.log"];
        if (![[NSFileManager defaultManager] fileExistsAtPath:logPath]) {
            [[NSFileManager defaultManager] createFileAtPath:logPath contents:[NSData data] attributes:nil];
        }
        NSFileHandle *logHandle = [NSFileHandle fileHandleForWritingAtPath:logPath];
        [logHandle seekToEndOfFile];
        NSMutableArray<NSString *> *arguments = [NSMutableArray arrayWithObject:
           [resources stringByAppendingPathComponent:@"bboy_companion.py"]];
        for (int i = 1; i < argc; ++i) {
            if (argv[i]) [arguments addObject:[NSString stringWithUTF8String:argv[i]]];
        }
        int rc = -1;
        if (!BBRun(chosen, arguments, env, resources, logHandle, &rc)) {
            BBShowMessage(@"Unable to launch Companion",
                          @"The Python app could not start. See ~/Library/Logs/B-Boy Companion/Companion.log for details.");
            return 6;
        }
        [logHandle closeFile];
        return rc;
    }
}
