// Hypermouse for macOS – data model, translations and key table.
// Same profiles.json format as the Linux and Windows versions (profiles can be exported/imported between them).
import Foundation
import AppKit

typealias Dict = [String: Any]

enum J {
    static func d(_ o: Any?) -> Dict? { o as? Dict }
    static func l(_ o: Any?) -> [Any]? { o as? [Any] }
    static func s(_ o: Any?) -> String? { o as? String }
    static func n(_ o: Any?, _ def: Int) -> Int {
        if let b = o as? Bool { return b ? 1 : 0 }
        if let i = o as? Int { return i }
        if let x = o as? Double { return Int(x) }
        if let x = o as? NSNumber { return x.intValue }
        return def
    }
    static func b(_ o: Any?, _ def: Bool) -> Bool {
        if let b = o as? Bool { return b }
        if let x = o as? NSNumber { return x.boolValue }
        return def
    }
    static func type(_ v: Any?) -> String? {
        if let d = v as? Dict { return d["type"] as? String }
        if let s = v as? String, !s.isEmpty { return "key" }
        return nil
    }
}

// ---------- translations ----------
enum Tr {
    static var lang = "en"
    private static var index: [String: Int] = {
        var m = [String: Int](); for (i, k) in Strings.keys.enumerated() { m[k] = i }; return m
    }()
    static func set(_ code: String?) {
        var c = code ?? "system"
        if c == "system" {
            let pref = Locale.preferredLanguages.first ?? "en"     // e.g. "sv-SE", "pt-BR"
            let full = pref.replacingOccurrences(of: "-", with: "_")
            c = Strings.langs[full] != nil ? full : String(pref.prefix(2))
        }
        lang = Strings.langs[c] != nil ? c : "en"
    }
    static func t(_ s: String) -> String {
        if lang == "en" { return s }
        if let i = index[s], let arr = Strings.langs[lang], !arr[i].isEmpty { return arr[i] }
        if let w = Strings.platform[s]?[lang] { return w }
        return s
    }
    /// Python-style "{}" placeholders, in order.
    static func f(_ s: String, _ a: Any...) -> String {
        var out = "", n = 0
        let t = Tr.t(s)
        var i = t.startIndex
        while i < t.endIndex {
            let nx = t.index(after: i)
            if t[i] == "{" && nx < t.endIndex && t[nx] == "}" {
                out += n < a.count ? "\(a[n])" : ""; n += 1; i = t.index(after: nx)
            } else { out.append(t[i]); i = nx }
        }
        return out
    }
}
func T(_ s: String) -> String { Tr.t(s) }

// ---------- keys: Linux key names <-> macOS virtual key codes ----------
enum Keys {
    static let codes: [String: UInt16] = {
        var m: [String: UInt16] = [
            "A": 0, "S": 1, "D": 2, "F": 3, "H": 4, "G": 5, "Z": 6, "X": 7, "C": 8, "V": 9, "B": 11, "Q": 12, "W": 13, "E": 14,
            "R": 15, "Y": 16, "T": 17, "1": 18, "2": 19, "3": 20, "4": 21, "6": 22, "5": 23, "EQUAL": 24, "9": 25, "7": 26,
            "MINUS": 27, "8": 28, "0": 29, "RIGHTBRACE": 30, "O": 31, "U": 32, "LEFTBRACE": 33, "I": 34, "P": 35, "ENTER": 36,
            "L": 37, "J": 38, "APOSTROPHE": 39, "K": 40, "SEMICOLON": 41, "BACKSLASH": 42, "COMMA": 43, "SLASH": 44, "N": 45,
            "M": 46, "DOT": 47, "TAB": 48, "SPACE": 49, "GRAVE": 50, "BACKSPACE": 51, "ESC": 53, "RIGHTMETA": 54, "LEFTMETA": 55,
            "LEFTSHIFT": 56, "CAPSLOCK": 57, "LEFTALT": 58, "LEFTCTRL": 59, "RIGHTSHIFT": 60, "RIGHTALT": 61, "RIGHTCTRL": 62,
            "F17": 64, "KPDOT": 65, "KPASTERISK": 67, "KPPLUS": 69, "NUMLOCK": 71, "KPSLASH": 75, "KPENTER": 76, "KPMINUS": 78,
            "F18": 79, "F19": 80, "KPEQUAL": 81, "KP0": 82, "KP1": 83, "KP2": 84, "KP3": 85, "KP4": 86, "KP5": 87, "KP6": 88,
            "KP7": 89, "F20": 90, "KP8": 91, "KP9": 92, "102ND": 10, "F5": 96, "F6": 97, "F7": 98, "F3": 99, "F8": 100, "F9": 101,
            "F11": 103, "F13": 105, "F16": 106, "F14": 107, "F10": 109, "F12": 111, "F15": 113, "INSERT": 114, "HOME": 115,
            "PAGEUP": 116, "DELETE": 117, "F4": 118, "END": 119, "F2": 120, "PAGEDOWN": 121, "F1": 122, "LEFT": 123, "RIGHT": 124,
            "DOWN": 125, "UP": 126]
        var out = [String: UInt16]()
        for (k, v) in m { out["KEY_" + k] = v }
        m.removeAll()
        return out
    }()
    static let names: [UInt16: String] = {
        var r = [UInt16: String]()
        for (k, v) in codes where r[v] == nil || k == "KEY_F13" { r[v] = k }
        return r
    }()
    // media keys are "system defined" events on macOS (NX_KEYTYPE_*)
    static let media: [String: Int32] = ["KEY_PLAYPAUSE": 16, "KEY_NEXTSONG": 17, "KEY_PREVIOUSSONG": 18,
                                         "KEY_VOLUMEUP": 0, "KEY_VOLUMEDOWN": 1, "KEY_MUTE": 7]
    static let modKey = ["C": "KEY_LEFTCTRL", "Shift": "KEY_LEFTSHIFT", "Alt": "KEY_LEFTALT", "Super": "KEY_LEFTMETA"]
    static let modifiers: Set<String> = ["KEY_LEFTCTRL", "KEY_RIGHTCTRL", "KEY_LEFTSHIFT", "KEY_RIGHTSHIFT", "KEY_LEFTALT",
                                         "KEY_RIGHTALT", "KEY_LEFTMETA", "KEY_RIGHTMETA"]
    /// "C-Shift-KEY_A" -> (modifier names, key)
    static func split(_ v: String) -> ([String], String) {
        let parts = v.components(separatedBy: "-")
        return (Array(parts.dropLast()), parts.last ?? "")
    }
}

// ---------- model ----------
enum Model {
    static let version = "1.1.7"
    static let dir: URL = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0].appendingPathComponent("Hypermouse")
    static var store: URL { dir.appendingPathComponent("profiles.json") }
    static var backups: URL { dir.appendingPathComponent("backups") }
    // fixed buttons (MMO side keypad 1–12 + wheel and extra mouse buttons)
    static let sources = ["KEY_1", "KEY_2", "KEY_3", "KEY_4", "KEY_5", "KEY_6", "KEY_7", "KEY_8", "KEY_9", "KEY_0", "KEY_MINUS", "KEY_EQUAL"]
    static let extra: [(String, String)] = [("XUpScroll", "Scroll up"), ("XDownScroll", "Scroll down"),
        ("XLeftScroll", "Wheel tilt left"), ("XRightScroll", "Wheel tilt right"), ("BTN_MIDDLE", "Middle button"),
        ("BTN_SIDE", "Back button"), ("BTN_EXTRA", "Forward button"), ("BTN_FORWARD", "Extra button (forward)"),
        ("BTN_BACK", "Extra button (back)"), ("BTN_TASK", "Extra button (task)")]
    // macOS shortcuts for the common actions (Cmd instead of Ctrl etc.)
    static let actions: [(String, String, String)] = [
        ("copy", "Copy", "Super-KEY_C"), ("paste", "Paste", "Super-KEY_V"), ("cut", "Cut", "Super-KEY_X"),
        ("undo", "Undo", "Super-KEY_Z"), ("redo", "Redo", "Shift-Super-KEY_Z"), ("selectall", "Select all", "Super-KEY_A"),
        ("back", "Back (browser, files)", "Super-KEY_LEFTBRACE"), ("forward", "Forward (browser, files)", "Super-KEY_RIGHTBRACE"),
        ("newtab", "New tab", "Super-KEY_T"), ("closetab", "Close tab", "Super-KEY_W"), ("reopentab", "Reopen closed tab", "Shift-Super-KEY_T"),
        ("nexttab", "Next tab", "C-KEY_TAB"), ("prevtab", "Previous tab", "C-Shift-KEY_TAB"), ("refresh", "Refresh", "Super-KEY_R"),
        ("zoomin", "Zoom in", "Super-KEY_EQUAL"), ("zoomout", "Zoom out", "Super-KEY_MINUS"),
        ("playpause", "Play / pause", "KEY_PLAYPAUSE"), ("nextsong", "Next track", "KEY_NEXTSONG"),
        ("prevsong", "Previous track", "KEY_PREVIOUSSONG"), ("volup", "Volume up", "KEY_VOLUMEUP"),
        ("voldown", "Volume down", "KEY_VOLUMEDOWN"), ("mute", "Mute", "KEY_MUTE"),
        ("screenshot", "Screenshot", "Shift-Super-KEY_5"), ("switchwin", "Switch window", "Super-KEY_TAB"),
        ("overview", "Overview / app menu", "C-KEY_UP"), ("lock", "Lock screen", "C-Super-KEY_Q"),
        ("enter", "Enter", "KEY_ENTER"), ("escape", "Escape", "KEY_ESC"), ("delete", "Delete key", "KEY_DELETE")]
    static let clicks: [(String, String, String)] = [("left", "Left click", "BTN_LEFT"), ("double", "Double click", "BTN_LEFT"),
        ("right", "Right click", "BTN_RIGHT"), ("middle", "Middle click", "BTN_MIDDLE")]
    static func action(_ id: String?) -> (String, String, String)? { actions.first { $0.0 == id } }
    static func click(_ id: String?) -> (String, String, String)? { clicks.first { $0.0 == id } }
    static func isFixed(_ s: String) -> Bool { sources.contains(s) || extra.contains { $0.0 == s } }

    static var profiles: [Dict] = []
    static var settings: Dict = [:]
    static let defaults: Dict = ["notify": true, "theme": "system", "turbo_rate": 10, "macro_delay": 50, "backups": true,
                                 "advanced": false, "language": "system", "stop_key": "C-Alt-Super-KEY_S"]
    static func setting(_ k: String) -> Any? { settings[k] ?? defaults[k] }
    static func setB(_ k: String) -> Bool { J.b(setting(k), false) }
    static func setN(_ k: String) -> Int { J.n(setting(k), 0) }
    static func setS(_ k: String) -> String? { J.s(setting(k)) }

    static func load() {
        profiles = []; settings = [:]
        if let data = try? Data(contentsOf: store) {
            if let d = (try? JSONSerialization.jsonObject(with: data)) as? Dict {
                profiles = (d["profiles"] as? [Any] ?? []).compactMap { $0 as? Dict }.filter { !(J.s($0["name"]) ?? "").isEmpty }
                settings = d["settings"] as? Dict ?? [:]
            } else {
                try? FileManager.default.copyItem(at: store, to: store.appendingPathExtension("broken"))
            }
        }
        for i in profiles.indices {
            if profiles[i]["apps"] as? [Any] == nil { profiles[i]["apps"] = [Any]() }
            if profiles[i]["binds"] as? Dict == nil { profiles[i]["binds"] = Dict() }
        }
        Tr.set(setS("language"))
    }
    static func json(_ o: Any) -> Data {
        (try? JSONSerialization.data(withJSONObject: o, options: [.prettyPrinted, .sortedKeys, .withoutEscapingSlashes])) ?? Data()
    }
    static func save() throws {
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        let tmp = store.appendingPathExtension("tmp")
        try json(["profiles": profiles, "settings": settings]).write(to: tmp)
        _ = try? FileManager.default.removeItem(at: store)
        try FileManager.default.moveItem(at: tmp, to: store)
        backup()
    }
    static func exportData(_ ps: [Dict]) -> Dict { ["format": "hypermouse", "version": 1, "profiles": ps] }
    static func backup() {
        guard setB("backups") else { return }
        let fm = FileManager.default
        try? fm.createDirectory(at: backups, withIntermediateDirectories: true)
        var files = ((try? fm.contentsOfDirectory(atPath: backups.path)) ?? []).filter { $0.hasSuffix(".hypermouse.json") }.sorted()
        var path: URL
        if let last = files.last, let a = try? fm.attributesOfItem(atPath: backups.appendingPathComponent(last).path),
           let m = a[.modificationDate] as? Date, Date().timeIntervalSince(m) < 600 {
            path = backups.appendingPathComponent(last)
        } else {
            let f = DateFormatter(); f.dateFormat = "yyyy-MM-dd_HH-mm-ss"
            path = backups.appendingPathComponent(f.string(from: Date()) + ".hypermouse.json")
        }
        try? json(exportData(profiles)).write(to: path)
        files = ((try? fm.contentsOfDirectory(atPath: backups.path)) ?? []).filter { $0.hasSuffix(".hypermouse.json") }.sorted()
        for f in files.dropLast(10) { try? fm.removeItem(at: backups.appendingPathComponent(f)) }
    }

    /// program matching: "Safari" == "safari.app" == "com.apple.Safari"
    static func norm(_ a: String?) -> String {
        var s = (a ?? "").trimmingCharacters(in: .whitespaces).lowercased()
        if s.hasSuffix(".app") { s.removeLast(4) }
        return s
    }
    static func profileIndex(for app: AppId?) -> Int? {
        if let app = app {
            let keys = Set([norm(app.name), norm(app.bundle), norm(app.exe)].filter { !$0.isEmpty })
            for (i, p) in profiles.enumerated() where !J.b(p["off"], false) && !J.b(p["everywhere"], false) {
                if ((p["apps"] as? [Any]) ?? []).contains(where: { keys.contains(norm(J.s($0))) }) { return i }
            }
        }
        return profiles.firstIndex { !J.b($0["off"], false) && J.b($0["everywhere"], false) }
    }

    // ---------- labels ----------
    static func sourceLabel(_ src: String) -> String {
        if let i = sources.firstIndex(of: src) { return Tr.f("Button {}", i + 1) }
        if let e = extra.first(where: { $0.0 == src }) { return T(e.1) }
        if src.hasPrefix("BTN_"), let n = Int(src.dropFirst(4)) { return Tr.f("Mouse key {}", n) }   // mouse button 9, 10 …
        return Tr.f("Mouse key {}", comboLabel(src))
    }
    static func comboLabel(_ v: String?) -> String {
        guard let v = v, !v.isEmpty else { return T("Choose") }
        let (mods, key0) = Keys.split(v)
        let names = ["C": "⌃", "Shift": "⇧", "Alt": "⌥", "Super": "⌘"]
        var key = key0.hasPrefix("KEY_") ? String(key0.dropFirst(4)) : key0
        let special = ["LEFTMETA": "⌘", "RIGHTMETA": "⌘", "LEFTALT": "⌥", "LEFTCTRL": "⌃", "LEFTSHIFT": "⇧", "ENTER": "↩", "ESC": "Esc",
                       "LEFT": "←", "RIGHT": "→", "UP": "↑", "DOWN": "↓", "TAB": "⇥", "SPACE": "Space", "BACKSPACE": "⌫", "DELETE": "⌦",
                       "LEFTBRACE": "[", "RIGHTBRACE": "]", "MINUS": "-", "EQUAL": "=", "COMMA": ",", "DOT": ".", "SLASH": "/",
                       "SEMICOLON": ";", "APOSTROPHE": "'", "GRAVE": "`", "BACKSLASH": "\\"]
        if let s = special[key] { key = s }
        else if key.count >= 3 && !(key.first == "F" && key.dropFirst().first?.isNumber == true) && !key.hasPrefix("KP") {
            key = key.prefix(1) + key.dropFirst().lowercased()
        }
        return mods.map { names[$0] ?? $0 }.joined() + key
    }
    static func simpleLabel(_ v: Any?) -> String {
        if J.s(v) == "self" { return T("Normal button") }
        if let d = v as? Dict {
            if J.s(d["type"]) == "action" { return action(J.s(d["id"])).map { T($0.1) } ?? T("Action") }
            if J.s(d["type"]) == "click" { return click(J.s(d["click"])).map { T($0.1) } ?? T("Click") }
        }
        return comboLabel(J.s(v))
    }
    static func pretty(_ v: Any?) -> String {
        guard let t = J.type(v) else { return T("Default") }
        let d = v as? Dict ?? [:]
        switch t {
        case "key": return comboLabel(J.s(v))
        case "action", "click": return simpleLabel(v)
        case "text":
            let x = (J.s(d["text"]) ?? "").replacingOccurrences(of: "\n", with: "⏎")
            return Tr.f("Text: {}", x.count <= 18 ? x : String(x.prefix(17)) + "…")
        case "disable": return T("Disabled")
        case "taphold": return Tr.f("Tap: {} · Hold: {}", simpleLabel(d["tap"]), simpleLabel(d["hold"]))
        case "toggle": return Tr.f("Hold down: {}", simpleLabel(d["key"]))
        case "nextprofile": return T("Next profile")
        case "macro":
            let st = (d["steps"] as? [Any]) ?? []
            return Tr.f("Macro: {}", st.prefix(4).map { pretty($0) }.joined(separator: " → ") + (st.count > 4 ? " …" : ""))
        case "turbo": return Tr.f("Turbo: {} ({}/s)", pretty(d["key"]), J.n(d["rate"], 10))
        case "script":
            let c = J.s(d["command"]) ?? ""
            return Tr.f("Script: {}", c.count <= 22 ? c : String(c.prefix(21)) + "…")
        default: return T("Default")
        }
    }
}

struct AppId: Equatable { var name: String?; var bundle: String?; var exe: String? }
