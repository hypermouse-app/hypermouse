// Hidden test modes (used to test Hypermouse without a person at the Mac):
//   --shots DIR   renders each page of the window to PNG files
//   --selftest    sends mouse events to itself and checks what comes out (needs Accessibility), log in $TMPDIR
//   --test-update DIR   checks GitHub, saves a picture of the update bar to DIR, then runs the update
import AppKit
import SwiftUI

enum TestMode {
    static var selftest = CommandLine.arguments.contains("--selftest")
    static var shotsDir: String? = { let a = CommandLine.arguments; if let i = a.firstIndex(of: "--shots"), i + 1 < a.count { return a[i + 1] }; return nil }()
    static var active: Bool { selftest || shotsDir != nil }
    static var updateDir: String? = { let a = CommandLine.arguments; if let i = a.firstIndex(of: "--test-update"), i + 1 < a.count { return a[i + 1] }; return nil }()
    static func testUpdate(_ dir: String) {
        AppState.shared.checkUpdate(force: true)
        DispatchQueue.main.asyncAfter(deadline: .now() + 5) {
            if let w = AppDelegate.shared.window,
               let img = CGWindowListCreateImage(.null, .optionIncludingWindow, CGWindowID(w.windowNumber), [.boundsIgnoreFraming, .bestResolution]) {
                try? NSBitmapImageRep(cgImage: img).representation(using: .png, properties: [:])?.write(to: URL(fileURLWithPath: "\(dir)/update-bar.png"))
            }
            try? "newVer=\(AppState.shared.newVer ?? "nil")\n".write(toFile: "\(dir)/update-check.txt", atomically: true, encoding: .utf8)
            AppState.shared.doUpdate()
        }
    }

    static func shots(_ dir: String) {
        let st = AppState.shared
        Model.profiles = [["name": "Final Fantasy XIV", "apps": ["ffxiv_dx11"], "binds": ["BTN_SIDE": "Shift-KEY_B",
            "BTN_EXTRA": ["type": "macro", "steps": ["KEY_1", "KEY_2", "KEY_3"], "delay": 50], "XUpScroll": ["type": "action", "id": "copy"]]]]
        Model.settings["seen_buttons"] = ["BTN_SIDE", "BTN_EXTRA", "KEY_F9"]
        st.rev += 1
        let tabs = ["buttons", "buttons-flash", "programs", "settings"]
        var i = 0
        func next() {
            guard let w = AppDelegate.shared.window, let v = w.contentView else { return }
            _ = v
            if i > 0, let img = CGWindowListCreateImage(.null, .optionIncludingWindow, CGWindowID(w.windowNumber), [.boundsIgnoreFraming, .bestResolution]) {
                let rep = NSBitmapImageRep(cgImage: img)
                try? rep.representation(using: .png, properties: [:])?.write(to: URL(fileURLWithPath: "\(dir)/\(tabs[i - 1]).png"))
            }
            if i == tabs.count { NSApp.terminate(nil); return }
            if tabs[i] == "buttons-flash" { st.flash = "BTN_SIDE" } else { st.flash = nil; st.tab = tabs[i] }
            i += 1
            DispatchQueue.main.asyncAfter(deadline: .now() + 1.2, execute: next)
        }
        DispatchQueue.main.asyncAfter(deadline: .now() + 1.5, execute: next)
    }

    // ---- self test ----
    static var got = [String]()
    static var log = ""
    static func w(_ s: String) { log += s + "\n"; try? log.write(toFile: NSTemporaryDirectory() + "hypermouse-selftest.txt", atomically: true, encoding: .utf8) }
    static func post(_ t: CGEventType, _ n: Int64) {
        let e = CGEvent(mouseEventSource: nil, mouseType: t, mouseCursorPosition: CGPoint(x: 400, y: 400), mouseButton: .center)
        e?.setIntegerValueField(.mouseEventButtonNumber, value: n); e?.post(tap: .cghidEventTap)
    }
    static func wheel(_ dy: Int32) {
        let e = CGEvent(scrollWheelEvent2Source: nil, units: .line, wheelCount: 1, wheel1: dy, wheel2: 0, wheel3: 0); e?.post(tap: .cghidEventTap)
    }
    static func run() {
        // a test profile that applies everywhere (in memory only – never saved)
        Model.profiles = [["name": "Selftest", "everywhere": true, "apps": [Any](), "binds": [
            "BTN_SIDE": "Shift-KEY_B",
            "BTN_EXTRA": ["type": "macro", "steps": ["KEY_A", "KEY_B", "KEY_C"], "delay": 40],
            "BTN_MIDDLE": ["type": "turbo", "key": "KEY_T", "rate": 10],
            "XUpScroll": ["type": "text", "text": "Hej då!"],
            "XDownScroll": ["type": "disable"],
            "BTN_9": "Super-KEY_C"]]]
        Model.settings["backups"] = false
        Engine.selfTestProfile = 0
        NSEvent.addLocalMonitorForEvents(matching: [.keyDown]) { e in
            let mods = e.modifierFlags.intersection([.shift, .command, .control, .option])
            got.append((mods.contains(.command) ? "cmd+" : "") + (mods.contains(.shift) ? "shift+" : "") + (e.charactersIgnoringModifiers ?? "?") + "|" + (e.characters ?? ""))
            return nil
        }
        let win = NSWindow(contentRect: NSRect(x: 200, y: 200, width: 400, height: 200), styleMask: [.titled], backing: .buffered, defer: false)
        win.title = "Hypermouse selftest"; win.makeKeyAndOrderFront(nil); NSApp.activate(ignoringOtherApps: true)
        w("accessibility: \(Engine.accessibilityOK(prompt: false)) tap: \(Engine.running)")
        let steps: [(String, () -> Void, Double, (([String]) -> Bool))] = [
            ("back -> Shift+B", { post(.otherMouseDown, 3); usleep(80000); post(.otherMouseUp, 3) }, 0.6, { $0.map { $0.lowercased() } == ["shift+b|b"] }),
            ("forward -> macro A B C", { post(.otherMouseDown, 4); post(.otherMouseUp, 4) }, 0.8, { $0.map { String($0.prefix(1)) } == ["a", "b", "c"] }),
            ("middle -> turbo T 10/s for 1 s", { post(.otherMouseDown, 2); usleep(1_000_000); post(.otherMouseUp, 2) }, 1.6, { (9...12).contains($0.count) && $0.allSatisfy { $0.hasPrefix("t") } }),
            ("scroll up -> text", { wheel(1) }, 0.8, { $0.map { String($0.split(separator: "|").last ?? "") }.joined() == "Hej då!" }),
            ("scroll down -> disabled", { wheel(-1) }, 0.6, { $0.isEmpty }),
            ("button 9 -> Cmd+C", { post(.otherMouseDown, 8); post(.otherMouseUp, 8) }, 0.6, { $0 == ["cmd+c|c"] }),
            ("unbound button 6 -> passes", { post(.otherMouseDown, 5); post(.otherMouseUp, 5) }, 0.5, { $0.isEmpty }),
        ]
        var k = 0, pass = 0
        func next() {
            if k == steps.count { w("RESULT \(pass)/\(steps.count)"); NSApp.terminate(nil); return }
            let s = steps[k]; got = []
            DispatchQueue.global().async { s.1() }
            DispatchQueue.main.asyncAfter(deadline: .now() + s.2) {
                let ok = s.3(got); if ok { pass += 1 }
                w("\(ok ? "PASS" : "FAIL") \(s.0): \(got)"); k += 1; next()
            }
        }
        DispatchQueue.main.asyncAfter(deadline: .now() + 1.0, execute: next)
    }
}
