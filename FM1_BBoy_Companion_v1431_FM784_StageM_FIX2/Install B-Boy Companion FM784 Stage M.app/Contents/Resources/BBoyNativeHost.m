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

// Match the architecture of Python's native modules, not the architecture
// Finder happened to select for this signed Objective-C host (Rosetta can
// launch this universal Python executable as x86_64 even on an ARM Mac).
// Explicit arch selection is used BOTH in detection AND in final execution.
static BOOL BBRunPython(NSString *python, NSString *cpu,
                        NSArray<NSString *> *args,
                        NSDictionary<NSString *,NSString *> *env, NSString *working,
                        NSFileHandle *output, int *status) {
    NSMutableArray<NSString *> *archArgs = [NSMutableArray arrayWithObjects:
        [@"-" stringByAppendingString:cpu], python, nil];
    [archArgs addObjectsFromArray:args];
    return BBRun(@"/usr/bin/arch", archArgs, env, working, output, status);
}

static void BBLog(NSFileHandle *log, NSString *message) {
    NSString *line = [message stringByAppendingString:@"\n"];
    [log writeData:[line dataUsingEncoding:NSUTF8StringEncoding]];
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
        // Record each interpreter probe so a future MIDI regression is diagnosable.
        NSString *logDir = [NSHomeDirectory() stringByAppendingPathComponent:@"Library/Logs/B-Boy Companion"];
        [[NSFileManager defaultManager] createDirectoryAtPath:logDir
                                  withIntermediateDirectories:YES attributes:nil error:nil];
        NSString *logPath = [logDir stringByAppendingPathComponent:@"Companion.log"];
        if (![[NSFileManager defaultManager] fileExistsAtPath:logPath]) {
            [[NSFileManager defaultManager] createFileAtPath:logPath contents:[NSData data] attributes:nil];
        }
        NSFileHandle *logHandle = [NSFileHandle fileHandleForWritingAtPath:logPath];
        [logHandle seekToEndOfFile];
        BBLog(logHandle, @"\n=== Companion 0.14.23 architecture-aware Python/MIDI auto-detect ===");

        // Finder may have a very different PATH from Terminal. Try explicit
        // framework, Homebrew and python.org symlink locations FIRST.
        NSMutableArray<NSString *> *candidates = [NSMutableArray arrayWithArray:@[
            @"/Library/Frameworks/Python.framework/Versions/3.13/bin/python3.13",
            @"/usr/local/bin/python3.13",
            @"/opt/homebrew/bin/python3.13",
            @"/opt/homebrew/opt/python@3.13/bin/python3.13",
            @"/usr/local/opt/python@3.13/bin/python3.13",
            @"/Library/Frameworks/Python.framework/Versions/3.14/bin/python3.14",
            @"/usr/local/bin/python3.14",
            @"/opt/homebrew/bin/python3.14",
            @"/Library/Frameworks/Python.framework/Versions/3.12/bin/python3.12",
            @"/usr/local/bin/python3.12",
            @"/opt/homebrew/bin/python3.12",
            @"/opt/homebrew/bin/python3",
            @"/usr/local/bin/python3"
        ]];
        // Capture the user's actual Terminal resolution of python3.13 too,
        // including shell-managed installations or PATH set by ~/.zshrc.
        NSTask *shell = [[NSTask alloc] init];
        shell.launchPath = @"/bin/zsh";
        shell.arguments = @[@"-lic", @"command -v python3.13"];
        NSPipe *shellOut = [NSPipe pipe];
        shell.standardOutput = shellOut;
        shell.standardError = [NSFileHandle fileHandleWithNullDevice];
        NSError *shellError = nil;
        if ([shell launchAndReturnError:&shellError]) {
            NSData *b = [[shellOut fileHandleForReading] readDataToEndOfFile];
            [shell waitUntilExit];
            if (shell.terminationStatus == 0) {
                NSString *discovered = [[NSString alloc] initWithData:b encoding:NSUTF8StringEncoding];
                NSString *path = [discovered stringByTrimmingCharactersInSet:[NSCharacterSet whitespaceAndNewlineCharacterSet]];
                if (path.length && [path hasPrefix:@"/"] && ![path containsString:@"\n"])
                    [candidates insertObject:path atIndex:0];
            }
        }
        NSString *home = NSHomeDirectory();
        [candidates addObject:[home stringByAppendingPathComponent:@".pyenv/shims/python3.13"]];
        [candidates addObject:[home stringByAppendingPathComponent:@".local/bin/python3.13"]];

        NSMutableDictionary<NSString *,NSString *> *env = [[[NSProcessInfo processInfo] environment] mutableCopy];
        env[@"PYTHONPATH"] = resources;
        env[@"BBOY_NATIVE_MIC_STATUS"] = permission;
        NSString *chosen = nil;
        NSString *chosenArch = nil;
        int bestScore = -1;
        NSMutableSet<NSString *> *seen = [NSMutableSet set];
        for (NSString *candidate in candidates) {
            if (access(candidate.fileSystemRepresentation, X_OK) != 0) continue;
            NSString *canonical = [candidate stringByResolvingSymlinksInPath];
            if ([seen containsObject:canonical]) continue;
            [seen addObject:canonical];
            // A universal Python executable may be launched under either ABI.
            // Prefer native ARM64, but also support Intel-only Macs/Python builds.
            for (NSString *cpu in @[@"arm64", @"x86_64"]) {
                BBLog(logHandle, [NSString stringWithFormat:@"Testing Python: %@ (%@)", candidate, cpu]);
                int rc = -1;
                if (!BBRunPython(candidate, cpu,
                       @[@"-c", @"import platform, tkinter, _tkinter; print('Python architecture:', platform.machine())"],
                       env, resources, logHandle, &rc) || rc != 0) {
                    BBLog(logHandle, @"  Tkinter/architecture: unavailable");
                    continue;
                }
                int midiRc = -1;
                BOOL midiLaunch = BBRunPython(candidate, cpu,
                    @[[resources stringByAppendingPathComponent:@"bboy_launch_probe.py"]],
                    env, resources, logHandle, &midiRc);
                int audioRc = -1;
                BOOL audioOK = BBRunPython(candidate, cpu,
                    @[@"-c", @"import bboy_record; bboy_record.list_inputs()"],
                    env, resources, logHandle, &audioRc) && audioRc == 0;
                int score = 0;
                if (midiLaunch && midiRc == 0) score += 100;
                else if (midiLaunch && midiRc == 5) score += 80;
                else if (midiLaunch && midiRc == 10) score += 30;
                if (audioOK) score += 10;
                BBLog(logHandle, [NSString stringWithFormat:@"  MIDI probe rc=%d, audio=%@, score=%d",
                                      midiRc, audioOK ? @"yes" : @"no", score]);
                if (score > bestScore) {
                    chosen = candidate;
                    chosenArch = cpu;
                    bestScore = score;
                }
            }
        }
        BBLog(logHandle, [NSString stringWithFormat:@"Selected Python: %@ (arch %@, score %d)",
                              chosen ?: @"NONE", chosenArch ?: @"NONE", bestScore]);
        if (!chosen) {
            BBShowMessage(@"Python unavailable", @"B-Boy Companion needs Python 3.12 or later with Tkinter. Your Python installations are unchanged.");
            return 5;
        }
        NSMutableArray<NSString *> *arguments = [NSMutableArray arrayWithObject:
           [resources stringByAppendingPathComponent:@"bboy_companion.py"]];
        for (int i = 1; i < argc; ++i) {
            if (argv[i]) [arguments addObject:[NSString stringWithUTF8String:argv[i]]];
        }
        int rc = -1;
        if (!BBRunPython(chosen, chosenArch, arguments, env, resources, logHandle, &rc)) {
            BBShowMessage(@"Unable to launch Companion",
                          @"The Python app could not start. See ~/Library/Logs/B-Boy Companion/Companion.log for details.");
            return 6;
        }
        [logHandle closeFile];
        return rc;
    }
}
