// Hypermouse for macOS – user interface (SwiftUI), menu bar item and app entry.
import SwiftUI
import AppKit
import UserNotifications
import UniformTypeIdentifiers

// ---------- shared state ----------
final class AppState: ObservableObject {
    static let shared = AppState()
    @Published var rev = 0                 // bump to redraw after Model changes
    @Published var tab = "buttons"
    @Published var profIndex = 0
    @Published var shiftLayer = false
    @Published var toast: String?
    @Published var flash: String?
    @Published var trusted = Engine.accessibilityOK(prompt: false)
    @Published var lang = Tr.lang
    @Published var newVer: String?         // a newer Hypermouse on GitHub
    @Published var checking = false
    @Published var updating = false
    var seen: [String] { (Model.settings["seen_buttons"] as? [Any] ?? []).compactMap { $0 as? String } }

    var prof: Dict? { profIndex >= 0 && profIndex < Model.profiles.count ? Model.profiles[profIndex] : nil }
    func update(_ f: (inout Dict) -> Void) {
        guard profIndex >= 0 && profIndex < Model.profiles.count else { return }
        f(&Model.profiles[profIndex])
    }
    func persist(_ msg: String? = nil) {
        do { try Model.save(); Engine.reload(); MenuBar.shared.refresh(); show(msg ?? T("Saved")) }
        catch { show(Tr.f("Could not save: {}", error.localizedDescription)) }
        rev += 1
    }
    func saveQuiet() { if !TestMode.active { try? Model.save() }; rev += 1 }
    private var toastTimer: Timer?
    func show(_ s: String) {
        toast = s; toastTimer?.invalidate()
        toastTimer = Timer.scheduledTimer(withTimeInterval: 2.2, repeats: false) { _ in self.toast = nil }
    }
    // ---------- updates ----------
    func checkUpdate(force: Bool) {
        if checking { return }
        checking = force
        DispatchQueue.global().async {
            let v = Updater.check(force: force)
            DispatchQueue.main.async {
                self.checking = false; self.newVer = v; MenuBar.shared.build()
                if let v = v, Model.setS("update_told") != v, AppDelegate.shared.window?.isVisible != true {
                    Model.settings["update_told"] = v; self.saveQuiet()
                    MenuBar.shared.notify(Tr.f("Hypermouse {} is available", v), T("Downloads and installs the new version. Your profiles are kept."))
                }
            }
        }
    }
    func doUpdate() {
        guard let v = newVer, !updating else { return }
        updating = true
        DispatchQueue.global().async {
            var err: String?
            do { try Updater.install(v) } catch { err = error.localizedDescription }
            DispatchQueue.main.async {
                if err == nil { Engine.releaseAll(); NSApp.terminate(nil); return }
                self.updating = false
                let a = NSAlert(); a.messageText = T("Update failed")
                a.informativeText = (err ?? "") + "\n\n" + T("Nothing was changed. The download page opens so you can get the new version by hand.")
                a.runModal()
                NSWorkspace.shared.open(URL(string: "https://github.com/\(Updater.repo)/releases/latest")!)
            }
        }
    }
    private var flashTimer: Timer?
    func seenButton(_ src: String) {
        if !Model.isFixed(src) || Model.extra.dropFirst(7).contains(where: { $0.0 == src }) || Model.sources.contains(src) {
            var s = seen
            if !s.contains(src) {
                s.append(src); Model.settings["seen_buttons"] = s; saveQuiet()
                if !Model.isFixed(src) || Model.sources.contains(src) { show(Tr.f("New button: {}", Model.sourceLabel(src))) }
            }
        }
        flash = src; flashTimer?.invalidate()
        flashTimer = Timer.scheduledTimer(withTimeInterval: 0.35, repeats: false) { _ in self.flash = nil }
    }
}

// ---------- key capture (physical keys, same names as on Linux/Windows) ----------
final class KeyCapture {
    static var monitor: Any?
    static func start(needModifier: Bool = false, _ done: @escaping (String?) -> Void) {
        stop()
        monitor = NSEvent.addLocalMonitorForEvents(matching: [.keyDown]) { e in
            guard let name = Keys.names[e.keyCode] else { return nil }
            var mods = [String]()
            let f = e.modifierFlags
            if f.contains(.control) { mods.append("C") }
            if f.contains(.shift) { mods.append("Shift") }
            if f.contains(.option) { mods.append("Alt") }
            if f.contains(.command) { mods.append("Super") }
            if name == "KEY_ESC" && mods.isEmpty { stop(); done(nil); return nil }
            if needModifier && mods.isEmpty { return nil }
            if e.isARepeat { return nil }
            done((mods + [name]).joined(separator: "-"))
            return nil
        }
    }
    static func stop() { if let m = monitor { NSEvent.removeMonitor(m); monitor = nil } }
}

// ---------- views ----------
// (view state lives in small ObservableObject classes: @State needs Xcode's SwiftUI macro plugin)
final class ProfileBarState: ObservableObject {
    @Published var asking: String?      // "new" | "rename"
    @Published var text = ""
    @Published var confirmDelete = false
}

final class BindRowState: ObservableObject {
    @Published var editing = false
}

final class ProgramsPageState: ObservableObject {
    @Published var adding = false
}

final class AddProgramSheetState: ObservableObject {
    @Published var selected = Set<String>()
    @Published var typed = ""
    @Published var picking = false
}

final class BindSheetState: ObservableObject {
    @Published var capturing: String?
    @Published var last: Date?
    @Published var kind = "action"
    @Published var actionId = Model.actions[0].0
    @Published var clickId = "double"
    @Published var key: Any?  = nil
    @Published var tkey: Any?  = nil
    @Published var tap: Any?  = "self"
    @Published var hold: Any?  = nil
    @Published var tog: Any?  = nil
    @Published var holdMs = 300.0
    @Published var rate = 10.0
    @Published var delay = 50.0
    @Published var timed = false
    @Published var steps = [String]()
    @Published var delays = [Int]()
    @Published var text = ""
    @Published var cmd = ""
    @Published var err = ""
}

final class SettingsPageState: ObservableObject {
    @Published var capturingStop = false
}


struct ContentView: View {
    @ObservedObject var st = AppState.shared
    var body: some View {
        NavigationSplitView {
            List(selection: Binding(get: { st.tab }, set: { if let v = $0 { st.tab = v } })) {
                Label(T("Buttons"), systemImage: "computermouse").tag("buttons")
                Label(T("Programs"), systemImage: "square.grid.2x2").tag("programs")
                Label(T("Settings"), systemImage: "gearshape").tag("settings")
            }
            .navigationSplitViewColumnWidth(190)
            .safeAreaInset(edge: .bottom) { Text("v" + Model.version).font(.caption).foregroundStyle(.secondary).padding(8) }
        } detail: {
            VStack(spacing: 0) {
                ProfileBar()
                Divider()
                if st.newVer != nil { UpdateBar(); Divider() }
                Group {
                    switch st.tab {
                    case "programs": ProgramsPage()
                    case "settings": SettingsPage()
                    default: ButtonsPage()
                    }
                }
            }
            .overlay(alignment: .bottom) {
                if let t = st.toast {
                    Text(t).padding(.horizontal, 16).padding(.vertical, 9).background(.black.opacity(0.8), in: Capsule())
                        .foregroundStyle(.white).padding(.bottom, 20).transition(.opacity)
                }
            }
            .animation(.easeInOut(duration: 0.2), value: st.toast)
        }
        .frame(minWidth: 760, minHeight: 540)
        .id(st.lang)
    }
}

struct ProfileBar: View {
    @StateObject private var s = ProfileBarState()
    @ObservedObject var st = AppState.shared
    var body: some View {
        let _ = st.rev
        HStack(spacing: 8) {
            Text(T("Profile")).foregroundStyle(.secondary)
            Picker("", selection: Binding(get: { st.profIndex }, set: { st.profIndex = $0; st.shiftLayer = false })) {
                ForEach(Array(Model.profiles.enumerated()), id: \.offset) { i, p in
                    Text((J.s(p["name"]) ?? "") + (J.b(p["off"], false) ? "  (" + T("off") + ")" : "")).tag(i)
                }
            }.labelsHidden().frame(maxWidth: 360)
            Button { s.text = ""; s.asking = "new" } label: { Image(systemName: "plus") }.help(T("New profile"))
            Button { s.text = J.s(st.prof?["name"]) ?? ""; s.asking = "rename" } label: { Image(systemName: "pencil") }.help(T("Rename profile")).disabled(st.prof == nil)
            Button { s.confirmDelete = true } label: { Image(systemName: "trash") }.help(T("Delete profile")).disabled(st.prof == nil)
            Menu {
                Button(T("Export this profile…")) { export(false) }.disabled(st.prof == nil)
                Button(T("Export all profiles…")) { export(true) }
                Button(T("Import profiles…")) { importProfiles() }
            } label: { Image(systemName: "line.3.horizontal") }.menuStyle(.borderlessButton).frame(width: 34).help(T("Save / load profiles"))
            Spacer()
        }
        .padding(.horizontal, 16).padding(.vertical, 10)
        .alert(s.asking == "new" ? T("New profile") : T("Rename profile"), isPresented: Binding(get: { s.asking != nil }, set: { if !$0 { s.asking = nil } })) {
            TextField("", text: $s.text)
            Button(s.asking == "new" ? T("Create") : T("Rename")) { save() }
            Button(T("Cancel"), role: .cancel) {}
        } message: { Text(s.asking == "new" ? T("What is the game or program called?") : T("New name for the profile:")) }
        .alert(Tr.f("Delete profile {}?", J.s(st.prof?["name"]) ?? ""), isPresented: $s.confirmDelete) {
            Button(T("Delete"), role: .destructive) {
                Model.profiles.remove(at: st.profIndex); st.profIndex = max(0, st.profIndex - 1); st.persist(T("Profile deleted"))
            }
            Button(T("Cancel"), role: .cancel) {}
        } message: { Text(T("Its bindings are removed. The buttons work as usual in those programs.")) }
    }
    func save() {
        let name = s.text.trimmingCharacters(in: .whitespaces)
        guard !name.isEmpty else { return }
        let exists = Model.profiles.enumerated().contains { $0.offset != (s.asking == "rename" ? st.profIndex : -1) && (J.s($0.element["name"]) ?? "").lowercased() == name.lowercased() }
        if exists { st.show(T("A profile with that name already exists")); return }
        if s.asking == "new" {
            Model.profiles.append(["name": name, "apps": [Any](), "binds": Dict()])
            st.profIndex = Model.profiles.count - 1; st.tab = "programs"
            st.persist(T("Profile created – choose its programs under Programs"))
        } else { st.update { $0["name"] = name }; st.persist(T("Renamed")) }
    }
    func export(_ all: Bool) {
        let ps = all ? Model.profiles : (st.prof.map { [$0] } ?? [])
        let p = NSSavePanel(); p.title = T("Export profiles")
        p.nameFieldStringValue = (all ? "hypermouse" : (J.s(st.prof?["name"]) ?? "profile").replacingOccurrences(of: "/", with: "-")) + ".hypermouse.json"
        guard p.runModal() == .OK, let url = p.url else { return }
        do { try Model.json(Model.exportData(ps)).write(to: url); st.show(Tr.f("Exported {} profile(s)", ps.count)) }
        catch { st.show(Tr.f("Could not export: {}", error.localizedDescription)) }
    }
    func importProfiles() {
        let p = NSOpenPanel(); p.title = T("Import profiles"); p.allowedContentTypes = [.json]
        guard p.runModal() == .OK, let url = p.url else { return }
        do {
            let d = try JSONSerialization.jsonObject(with: Data(contentsOf: url)) as? Dict ?? [:]
            var list = (d["profiles"] as? [Any] ?? []).compactMap { $0 as? Dict }.filter { !(J.s($0["name"]) ?? "").isEmpty }
            guard ["hypermouse", "mouse-bindings"].contains(J.s(d["format"]) ?? ""), !list.isEmpty else { throw NSError(domain: "hm", code: 1, userInfo: [NSLocalizedDescriptionKey: "not a Hypermouse file"]) }
            var names = Set(Model.profiles.map { (J.s($0["name"]) ?? "").lowercased() })
            for i in list.indices {
                let base = J.s(list[i]["name"])!; var n = 2
                while names.contains((J.s(list[i]["name"]) ?? "").lowercased()) { list[i]["name"] = "\(base) (\(n))"; n += 1 }
                names.insert((J.s(list[i]["name"]) ?? "").lowercased())
                if list[i]["apps"] as? [Any] == nil { list[i]["apps"] = [Any]() }
                if list[i]["binds"] as? Dict == nil { list[i]["binds"] = Dict() }
                Model.profiles.append(list[i])
            }
            st.profIndex = Model.profiles.count - 1
            st.persist(Tr.f("Imported {} profile(s)", list.count))
        } catch { st.show(Tr.f("Could not import: {}", error.localizedDescription)) }
    }
}

struct UpdateBar: View {
    @ObservedObject var st = AppState.shared
    var body: some View {
        HStack(spacing: 12) {
            Image(systemName: "arrow.down.circle.fill").foregroundStyle(Color.accentColor).font(.title2)
            VStack(alignment: .leading, spacing: 2) {
                Text(Tr.f("Hypermouse {} is available", st.newVer ?? "")).font(.headline)
                Text(T(st.updating ? "Hypermouse restarts by itself when it is done." : "Downloads and installs the new version. Your profiles are kept."))
                    .font(.caption).foregroundStyle(.secondary)
            }
            Spacer()
            if st.updating { ProgressView().controlSize(.small) }
            Button(st.updating ? T("Downloading…") : T("Update")) { st.doUpdate() }
                .buttonStyle(.borderedProminent).disabled(st.updating)
                .help(T("Downloads and installs the new version. Your profiles are kept."))
        }
        .padding(.horizontal, 16).padding(.vertical, 10)
        .background(Color.accentColor.opacity(0.08))
    }
}

struct PermissionBanner: View {
    @ObservedObject var st = AppState.shared
    var body: some View {
        if !st.trusted {
            Section {
                VStack(alignment: .leading, spacing: 6) {
                    Text(T("Hypermouse needs permission to see your mouse buttons.")).font(.headline)
                    Text(T("Open System Settings → Privacy & Security → Accessibility and switch on Hypermouse.")).foregroundStyle(.secondary)
                    Button(T("Open System Settings")) { Perm.openAccessibility() }
                }.padding(.vertical, 4)
            }
        }
    }
}

struct BindRow: View {
    @StateObject private var s = BindRowState()
    @ObservedObject var st = AppState.shared
    let src: String, title: String, layer: String
    var body: some View {
        let v = (st.prof?[layer] as? Dict)?[src]
        let hs = J.s(st.prof?["shift_btn"]) == src
        HStack {
            Text(title)
            Spacer()
            if hs { Text(T("Hypershift key")).foregroundStyle(.secondary) }
            else {
                Button(Model.pretty(v)) { s.editing = true }.foregroundStyle(v == nil ? .secondary : .primary)
                if v != nil {
                    Button { st.update { var b = $0[layer] as? Dict ?? [:]; b[src] = nil; $0[layer] = b }; st.persist() } label: { Image(systemName: "arrow.uturn.backward") }
                        .buttonStyle(.borderless).help(T("Back to default"))
                }
            }
        }
        // lights up at once, then fades back slowly (same feel as on Linux); drawn behind the row's content
        // so the grouped form keeps its own row background and rounded corners
        .background(Color.accentColor.opacity(st.flash == src ? 0.4 : 0)
            .padding(EdgeInsets(top: -7, leading: -10, bottom: -7, trailing: -10)))
        .animation(st.flash == src ? .easeIn(duration: 0.06) : .easeOut(duration: 0.65), value: st.flash)
        .sheet(isPresented: $s.editing) {
            BindSheet(title: title, value: v, allowHold: !src.hasPrefix("X") && layer == "binds") { nv in
                st.update { var b = $0[layer] as? Dict ?? [:]; b[src] = nv; $0[layer] = b }
                st.persist()
            }
        }
    }
}

struct ButtonsPage: View {
    @ObservedObject var st = AppState.shared
    var body: some View {
        let _ = st.rev
        if let p = st.prof {
            let layer = st.shiftLayer ? "binds_shift" : "binds"
            let hs = J.s(p["shift_btn"])
            let bound = Set(["binds", "binds_shift"].flatMap { ((p[$0] as? Dict) ?? [:]).keys })
            let seen = Set(st.seen)
            ScrollViewReader { proxy in
                Form {
                    PermissionBanner()
                    // first start: a short guide (new users only – someone with bindings already knows the app)
                    if !(Model.settings["welcomed"] as? Bool ?? false) &&
                        !Model.profiles.contains(where: { !((($0["binds"] as? Dict) ?? [:]).isEmpty) }) {
                        Section(T("Welcome to Hypermouse")) {
                            VStack(alignment: .leading, spacing: 8) {
                                Text("1.  " + T("Press every button on your mouse once, and scroll – each one lights up and gets its own row."))
                                Text("2.  " + T("Click a button's binding to give it a new job: a key, a shortcut, a macro, turbo and more."))
                                Text("3.  " + T("Want different buttons per game? Make a profile and add the game under Programs."))
                                HStack {
                                    Spacer()
                                    Button(T("Got it")) { Model.settings["welcomed"] = true; st.saveQuiet() }
                                        .buttonStyle(.borderedProminent).help(T("Hides this guide. Your buttons stay as they are."))
                                }
                            }.padding(.vertical, 4)
                        }
                    }
                    if hs != nil && Model.setB("advanced") {
                        Section(T("Layer")) {
                            Picker("", selection: $st.shiftLayer) {
                                Text(T("Normal")).tag(false)
                                Text(Tr.f("Hypershift (hold {})", Model.sourceLabel(hs!))).tag(true)
                            }.pickerStyle(.segmented).labelsHidden()
                        }
                    }
                    Section {
                        ForEach(Model.extra.filter { e in Model.extra.prefix(7).contains { $0.0 == e.0 } || seen.contains(e.0) || bound.contains(e.0) }, id: \.0) { e in
                            BindRow(src: e.0, title: T(e.1), layer: layer).id(e.0)
                        }
                    } header: { Text(T("Wheel and other buttons")) } footer: {
                        Text(T("Press a mouse button and its row lights up. Click a binding to choose a key, ") + T("a macro, turbo or a script. ↺ = default.") +
                             " " + T("Binding scroll up/down replaces normal scrolling in that program."))
                    }
                    if Model.sources.contains(where: { seen.contains($0) || bound.contains($0) }) {
                        Section(T("Side buttons 1–12 (MMO mice)")) {
                            ForEach(Array(Model.sources.enumerated()), id: \.offset) { i, s in BindRow(src: s, title: Tr.f("Button {}", i + 1), layer: layer).id(s) }
                        }
                    }
                    let others = (st.seen + bound.sorted()).filter { !Model.isFixed($0) }.reduce(into: [String]()) { if !$0.contains($1) { $0.append($1) } }
                    Section {
                        ForEach(others, id: \.self) { k in BindRow(src: k, title: Model.sourceLabel(k), layer: layer).id(k) }
                    } header: { Text(T("Other buttons on your mouse")) } footer: {
                        Text(T("Buttons your mouse sends as keys (common on budget mice). Press one and it shows up here."))
                    }
                    Section {
                        Button(T("Reset all"), role: .destructive) {
                            st.update { $0[layer] = Dict() }; st.persist(T("All back to default"))
                        }.help(T("Set every button in this profile back to default"))
                    }
                }
                .formStyle(.grouped)
                .onChange(of: st.flash) { f in if let f = f { withAnimation { proxy.scrollTo(f) } } }
            }
        } else {
            VStack(spacing: 14) {
                Text(T("No profiles yet. Create one for your game or program.")).foregroundStyle(.secondary)
                Button(T("New profile")) {
                    Model.profiles.append(["name": T("New profile"), "apps": [Any](), "binds": Dict()])
                    st.profIndex = Model.profiles.count - 1; st.tab = "programs"; st.persist()
                }.buttonStyle(.borderedProminent)
            }.frame(maxWidth: .infinity, maxHeight: .infinity)
        }
    }
}

struct ProgramsPage: View {
    @StateObject private var s = ProgramsPageState()
    @ObservedObject var st = AppState.shared
    var body: some View {
        let _ = st.rev
        if let p = st.prof {
            Form {
                Section {
                    Toggle(isOn: Binding(get: { !J.b(p["off"], false) }, set: { on in st.update { $0["off"] = on ? nil : true }; st.persist(on ? nil : T("Profile off")) })) {
                        VStack(alignment: .leading) { Text(T("Profile on")); Text(T("Turn it off to keep the profile without using it")).font(.caption).foregroundStyle(.secondary) }
                    }
                    Toggle(isOn: Binding(get: { J.b(p["everywhere"], false) }, set: { on in st.update { $0["everywhere"] = on ? true : nil }
                        st.persist(on ? T("Applies to all programs") : T("Applies to chosen programs")) })) {
                        VStack(alignment: .leading) { Text(T("All programs")); Text(T("Use this profile everywhere (program profiles still win in their programs)")).font(.caption).foregroundStyle(.secondary) }
                    }
                }.toggleStyle(.switch)
                if !J.b(p["everywhere"], false) {
                    let apps = (p["apps"] as? [Any] ?? []).compactMap { $0 as? String }
                    Section {
                        if apps.isEmpty { Text(T("No programs yet")).foregroundStyle(.secondary) }
                        ForEach(apps, id: \.self) { a in
                            HStack { Text(a); Spacer()
                                Button { st.update { $0["apps"] = apps.filter { $0 != a } }; st.persist(T("Program removed")) } label: { Image(systemName: "minus.circle") }
                                    .buttonStyle(.borderless).help(T("Remove program"))
                            }
                        }
                        Button(T("Add program")) { s.adding = true }
                    } header: { Text(T("Applies to")) } footer: {
                        Text(T("This profile's bindings only work in these programs. ") + T("Everywhere else the buttons work as usual."))
                    }
                }
                if Model.setB("advanced") {
                    Section(T("Hypershift")) {
                        Picker(T("Hypershift button"), selection: Binding(get: { J.s(p["shift_btn"]) ?? "" }, set: { v in
                            st.update { $0["shift_btn"] = v.isEmpty ? nil : v; if !v.isEmpty { var b = $0["binds"] as? Dict ?? [:]; b[v] = nil; $0["binds"] = b } }
                            st.persist(Tr.f("Hypershift: {}", v.isEmpty ? T("off") : Model.sourceLabel(v)))
                        })) {
                            Text(T("Off")).tag("")
                            ForEach(shiftChoices(), id: \.self) { k in Text(Model.sourceLabel(k)).tag(k) }
                        }
                        Text(T("Hold it to give every other button a second binding")).font(.caption).foregroundStyle(.secondary)
                    }
                }
            }
            .formStyle(.grouped)
            .sheet(isPresented: $s.adding) { AddProgramSheet { names in
                var apps = (st.prof?["apps"] as? [Any] ?? []).compactMap { $0 as? String }
                var n = 0
                for a in names where !apps.contains(where: { Model.norm($0) == Model.norm(a) }) { apps.append(a); n += 1 }
                if n > 0 { st.update { $0["apps"] = apps }; st.persist(names.count == 1 ? Tr.f("Added: {}", names[0]) : T("Program added")) }
            } }
        } else { ButtonsPage() }
    }
    func shiftChoices() -> [String] {
        var l = Model.extra.map { $0.0 }.filter { !$0.hasPrefix("X") }
        for k in AppState.shared.seen where !l.contains(k) && !k.hasPrefix("X") { l.append(k) }
        return l
    }
}

struct AddProgramSheet: View {
    @StateObject private var s = AddProgramSheetState()
    var done: ([String]) -> Void
    @Environment(\.dismiss) var dismiss
    let apps: [String] = NSWorkspace.shared.runningApplications.filter { $0.activationPolicy == .regular && $0.processIdentifier != ProcessInfo.processInfo.processIdentifier }
        .compactMap { $0.localizedName }.reduce(into: [String]()) { if !$0.contains($1) { $0.append($1) } }.sorted()
    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            Text(T("Add program")).font(.headline)
            Text(T("Pick from what is open right now. Start the game first if it is not listed.")).foregroundStyle(.secondary)
            List(apps, id: \.self, selection: $s.selected) { Text($0) }.frame(height: 240)
            TextField(T("Type the app's name, e.g. Safari"), text: $s.typed)
            HStack {
                Button(s.picking ? T("Click on the program's window now…") : T("Pick window…")) { pick() }.disabled(s.picking)
                Spacer()
                Button(T("Cancel")) { dismiss() }.keyboardShortcut(.cancelAction)
                Button(T("Add")) {
                    var l = Array(s.selected)
                    for x in s.typed.components(separatedBy: ",") where !x.trimmingCharacters(in: .whitespaces).isEmpty { l.append(x.trimmingCharacters(in: .whitespaces)) }
                    if !l.isEmpty { done(l); dismiss() }
                }.keyboardShortcut(.defaultAction)
            }
        }.padding(20).frame(width: 480)
    }
    func pick() {
        s.picking = true
        DispatchQueue.main.asyncAfter(deadline: .now() + 3) {
            s.picking = false
            if let a = NSWorkspace.shared.frontmostApplication, a.processIdentifier != ProcessInfo.processInfo.processIdentifier, let n = a.localizedName { s.typed = n }
            else { AppState.shared.show(T("No window picked – switch to the program within 3 seconds")) }
            NSApp.activate(ignoringOtherApps: true)
        }
    }
}

// A key, common action or click: click to press a key, or pick from the menu.
struct KeyPicker: View {
    @Binding var value: Any?
    var allowSelf = false, allowClicks = true
    @Binding var capturing: String?
    let id: String
    var body: some View {
        HStack(spacing: 2) {
            Button(capturing == id ? T("Press a key…") : (value == nil ? T("Choose") : Model.simpleLabel(value))) {
                capturing = id
                KeyCapture.start { c in capturing = nil; KeyCapture.stop(); if let c = c { value = c } }
            }
            Menu {
                if allowSelf { Button(T("Normal button")) { value = "self" } }
                if allowClicks { ForEach(Model.clicks, id: \.0) { c in Button(T(c.1)) { value = ["type": "click", "click": c.0] } } ; Divider() }
                ForEach(Model.actions, id: \.0) { a in Button(T(a.1)) { value = ["type": "action", "id": a.0] } }
            } label: { EmptyView() }.menuStyle(.borderlessButton).frame(width: 22).help(T("Pick from a list"))
        }
    }
}

struct BindSheet: View {
    @StateObject private var s = BindSheetState()
    let title: String
    let value: Any?
    let allowHold: Bool
    var done: (Any?) -> Void
    @Environment(\.dismiss) var dismiss
    static let basic = [("action", "Common action"), ("key", "Key or shortcut"), ("click", "Mouse click"), ("disable", "Do nothing (disable button)"), ("script", "Run command / script")]
    static let advanced = [("taphold", "Tap / hold (two actions)"), ("toggle", "Hold down (press again to let go)"), ("macro", "Macro (several keys)"),
                           ("turbo", "Turbo (hold = repeat)"), ("text", "Type text"), ("nextprofile", "Switch to next profile")]
    var types: [(String, String)] {
        let t = J.type(value)
        return BindSheet.basic + BindSheet.advanced.filter { (Model.setB("advanced") || $0.0 == t) && (allowHold || ($0.0 != "turbo" && $0.0 != "taphold")) }
    }
    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            Text(title).font(.headline).padding([.top, .horizontal], 20)
            Form {
                Picker(T("Action"), selection: $s.kind) { ForEach(types, id: \.0) { Text(T($0.1)).tag($0.0) } }
                switch s.kind {
                case "action":
                    Picker(T("Does"), selection: $s.actionId) { ForEach(Model.actions, id: \.0) { Text(T($0.1)).tag($0.0) } }
                case "click":
                    Picker(T("Click"), selection: $s.clickId) { ForEach(Model.clicks, id: \.0) { Text(T($0.1)).tag($0.0) } }
                case "key":
                    Section { LabeledContent(T("Sends")) { capButton("key", $s.key) } } footer: { Text(T("Click the button, then press the key or combination.")) }
                case "text":
                    Section { TextField(T("Text to type"), text: $s.text) } footer: { Text(T("Text to type") + " (\\n = Enter)") }
                case "disable":
                    Text(T("The button does nothing in this profile's programs.")).foregroundStyle(.secondary)
                case "nextprofile":
                    Text(T("Switches between the profiles that share the program you are in. ") + T("Make several profiles for the same program to use it.")).foregroundStyle(.secondary)
                case "taphold":
                    Section {
                        LabeledContent(T("Tap")) { KeyPicker(value: $s.tap, allowSelf: true, capturing: $s.capturing, id: "tap") }
                        LabeledContent(T("Hold")) { KeyPicker(value: $s.hold, capturing: $s.capturing, id: "hold") }
                        LabeledContent(T("Hold longer than (ms)")) { Stepper("\(Int(s.holdMs))", value: $s.holdMs, in: 100...1500, step: 50) }
                    } footer: { Text(T("A quick press does one thing, holding the button does another.")) }
                case "toggle":
                    Section { LabeledContent(T("Holds down")) { KeyPicker(value: $s.tog, allowClicks: false, capturing: $s.capturing, id: "tog") } }
                        footer: { Text(T("Press once and the key stays held down (great for auto-walk). ") + T("Press again to let go.")) }
                case "macro":
                    Section {
                        Text(s.steps.isEmpty ? (s.capturing == "macro" ? T("Press keys…") : T("No keys yet")) : s.steps.map { Model.pretty($0) }.joined(separator: " → "))
                            .frame(maxWidth: .infinity, minHeight: 40, alignment: .topLeading)
                        HStack {
                            Text(T("Keys in order")); Spacer()
                            Button(s.capturing == "macro" ? T("Stop") : T("Record")) { s.capturing == "macro" ? stopCap() : record() }
                                .tint(s.capturing == "macro" ? .red : nil).buttonStyle(.borderedProminent)
                            Button { if !s.steps.isEmpty { s.steps.removeLast() }; while s.delays.count > max(0, s.steps.count - 1) { s.delays.removeLast() } } label: { Image(systemName: "delete.left") }.help(T("Remove last key"))
                            Button { s.steps.removeAll(); s.delays.removeAll() } label: { Image(systemName: "xmark") }.help(T("Clear"))
                        }
                        Toggle(isOn: $s.timed) { VStack(alignment: .leading) { Text(T("Record my pauses")); Text(T("Keep the pauses exactly as you press the keys")).font(.caption).foregroundStyle(.secondary) } }.toggleStyle(.switch)
                        if !s.timed { LabeledContent(T("Pause between keys (ms)")) { Stepper("\(Int(s.delay))", value: $s.delay, in: 0...2000, step: 10) } }
                    } footer: { Text(T("Click Record and press the keys one after another. ") + T("Esc or Stop ends the recording.")) }
                case "turbo":
                    Section {
                        LabeledContent(T("Repeats")) { capButton("turbo", $s.tkey) }
                        LabeledContent(T("Presses per second")) { Stepper("\(Int(s.rate))", value: $s.rate, in: 1...30) }
                    } footer: { Text(T("While you hold the mouse button, the key is pressed again and ") + T("again – like a turbo button. It stops when you let go.")) }
                default:
                    Section { TextField(T("Command"), text: $s.cmd)
                        Button(T("Choose a script file")) { let p = NSOpenPanel(); if p.runModal() == .OK, let u = p.url { s.cmd = "'" + u.path + "'" } }
                    } footer: { Text(T("Runs a command or a script file when you press the button (with zsh, as you).")) }
                }
            }.formStyle(.grouped)
            HStack {
                Text(s.err).foregroundStyle(.red)
                Spacer()
                Button(T("Cancel")) { KeyCapture.stop(); dismiss() }.keyboardShortcut(.cancelAction)
                Button(T("Save")) { save() }.keyboardShortcut(.defaultAction)
            }.padding(16)
        }
        .frame(width: 520, height: s.kind == "macro" ? 520 : 400)
        .onAppear(perform: load)
        .onDisappear { KeyCapture.stop() }
        .onChange(of: s.kind) { _ in stopCap(); s.err = "" }
    }
    func capButton(_ id: String, _ b: Binding<Any?>) -> some View {
        Button(s.capturing == id ? T("Press a key…") : (b.wrappedValue == nil ? T("Choose key") : Model.pretty(b.wrappedValue))) {
            s.capturing = id
            KeyCapture.start { c in KeyCapture.stop(); s.capturing = nil; if let c = c { b.wrappedValue = c } }
        }
    }
    func record() {
        s.capturing = "macro"; s.last = nil
        KeyCapture.start { c in
            guard let c = c else { stopCap(); return }
            if !s.steps.isEmpty, let l = s.last {
                while s.delays.count > s.steps.count - 1 { s.delays.removeLast() }
                while s.delays.count < s.steps.count - 1 { s.delays.append(Int(s.delay)) }
                s.delays.append(Int(Date().timeIntervalSince(l) * 1000))
            }
            s.last = Date(); s.steps.append(c)
        }
    }
    func stopCap() { KeyCapture.stop(); s.capturing = nil }
    func load() {
        let t = J.type(value) ?? "action"
        let d = value as? Dict ?? [:]
        s.kind = types.contains { $0.0 == t } ? t : "action"
        switch t {
        case "key": s.key = value
        case "action": s.actionId = J.s(d["id"]) ?? s.actionId
        case "click": s.clickId = J.s(d["click"]) ?? "double"
        case "text": s.text = (J.s(d["text"]) ?? "").replacingOccurrences(of: "\n", with: "\\n")
        case "taphold": s.tap = d["tap"] ?? "self"; s.hold = d["hold"]; s.holdMs = Double(J.n(d["ms"], 300))
        case "toggle": s.tog = d["key"]
        case "macro": s.steps = (d["steps"] as? [Any] ?? []).compactMap { $0 as? String }; s.delays = (d["delays"] as? [Any] ?? []).map { J.n($0, 0) }
            s.timed = !s.delays.isEmpty; s.delay = Double(J.n(d["delay"], 50))
        case "turbo": s.tkey = d["key"]; s.rate = Double(J.n(d["rate"], 10))
        case "script": s.cmd = J.s(d["command"]) ?? ""
        default: break
        }
        if t != "macro" { s.delay = Double(Model.setN("macro_delay")) }
        if t != "turbo" { s.rate = Double(max(1, Model.setN("turbo_rate"))) }
    }
    func save() {
        var v: Any? = nil
        switch s.kind {
        case "key": v = s.key
        case "macro":
            if !s.steps.isEmpty { var d: Dict = ["type": "macro", "steps": s.steps, "delay": Int(s.delay)]
                if s.timed && s.steps.count > 1 && s.delays.count == s.steps.count - 1 { d["delays"] = s.delays }; v = d }
        case "taphold":
            guard s.hold != nil else { s.err = T("Hold") + ": " + T("Choose"); return }
            v = ["type": "taphold", "tap": s.tap ?? "self", "hold": s.hold!, "ms": Int(s.holdMs)] as Dict
        case "toggle":
            var combo = J.s(s.tog)
            if let d = s.tog as? Dict, let a = Model.action(J.s(d["id"])) { combo = a.2 }
            v = (combo ?? "").isEmpty ? nil : ["type": "toggle", "key": combo!] as Dict
        case "nextprofile": v = ["type": "nextprofile"] as Dict
        case "turbo": v = s.tkey == nil ? nil : ["type": "turbo", "key": s.tkey!, "rate": Int(s.rate)] as Dict
        case "action": v = ["type": "action", "id": s.actionId] as Dict
        case "click": v = ["type": "click", "click": s.clickId] as Dict
        case "disable": v = ["type": "disable"] as Dict
        case "text": let raw = s.text.replacingOccurrences(of: "\\n", with: "\n"); v = raw.isEmpty ? nil : ["type": "text", "text": raw] as Dict
        default: let c = s.cmd.trimmingCharacters(in: .whitespaces); v = c.isEmpty ? nil : ["type": "script", "command": c] as Dict
        }
        KeyCapture.stop(); done(v); dismiss()
    }
}

struct SettingsPage: View {
    @StateObject private var s = SettingsPageState()
    @ObservedObject var st = AppState.shared
    var body: some View {
        let _ = st.rev
        Form {
            Section(T("Appearance")) {
                Picker(T("Theme"), selection: Binding(get: { Model.setS("theme") ?? "system" }, set: { Model.settings["theme"] = $0; st.saveQuiet(); applyTheme() })) {
                    Text(T("Follow system")).tag("system"); Text(T("Light")).tag("light"); Text(T("Dark")).tag("dark")
                }
                Picker(T("Language"), selection: Binding(get: { Model.setS("language") ?? "system" }, set: { v in
                    Model.settings["language"] = v; st.saveQuiet(); Tr.set(v); st.lang = Tr.lang; MenuBar.shared.build()
                })) {
                    Text(T("Follow system")).tag("system")
                    ForEach(Strings.names, id: \.0) { Text($0.1).tag($0.0) }
                }
            }
            Section(T("General")) {
                Toggle(isOn: Binding(get: { Engine.enabled }, set: { if $0 != Engine.enabled { MenuBar.shared.toggle() } })) {
                    VStack(alignment: .leading) { Text(T("Mouse bindings on")); Text(T("Turns all mouse bindings off and on")).font(.caption).foregroundStyle(.secondary) } }
                Toggle(T("Notice when a profile becomes active"), isOn: Binding(get: { Model.setB("notify") }, set: { Model.settings["notify"] = $0; st.saveQuiet(); MenuBar.shared.build() }))
                Toggle(isOn: Binding(get: { Login.on }, set: { Login.on = $0; st.rev += 1 })) {
                    VStack(alignment: .leading) { Text(T("Start at login")); Text(T("Turn mouse bindings on automatically when you log in")).font(.caption).foregroundStyle(.secondary) } }
                LabeledContent {
                    Button(s.capturingStop ? T("Press a key…") : Model.comboLabel(Model.setS("stop_key"))) {
                        s.capturingStop = true
                        KeyCapture.start(needModifier: true) { c in
                            KeyCapture.stop(); s.capturingStop = false
                            if let c = c { Model.settings["stop_key"] = c; st.saveQuiet(); Hotkey.register(c); st.show(Tr.f("Emergency stop: {}", Model.comboLabel(c))) }
                        }
                    }
                } label: { VStack(alignment: .leading) { Text(T("Emergency stop shortcut")); Text(T("Turns all mouse bindings off and on")).font(.caption).foregroundStyle(.secondary) } }
                LabeledContent {
                    Button(T("Check for updates")) { st.checkUpdate(force: true) }
                        .disabled(st.checking || st.updating).help(T("Asks GitHub right now if there is a newer Hypermouse"))
                } label: { VStack(alignment: .leading) {
                    Text(Tr.f("Version {}", Model.version))
                    Text(st.checking ? T("Checking…") : st.newVer != nil ? Tr.f("Hypermouse {} is available", st.newVer!) : T("Up to date")).font(.caption).foregroundStyle(.secondary)
                } }
            }.toggleStyle(.switch)
            Section(T("Permissions")) {
                perm(T("Accessibility"), T("Needed for all mouse buttons"), st.trusted) { Perm.openAccessibility() }
                perm(T("Input Monitoring"), T("Needed for buttons your mouse sends as keys"), Keypad.shared.status == "ok") { Perm.openInputMonitoring() }
            }
            Section(T("Advanced")) {
                Toggle(isOn: Binding(get: { Model.setB("advanced") }, set: { Model.settings["advanced"] = $0; st.saveQuiet() })) {
                    VStack(alignment: .leading) { Text(T("Advanced features")); Text(T("Hypershift, tap/hold, macros, turbo, scripts and more")).font(.caption).foregroundStyle(.secondary) } }
                    .toggleStyle(.switch)
            }
            if Model.setB("advanced") {
                Section(T("Defaults for new bindings")) {
                    Stepper("\(T("Turbo presses per second")): \(Model.setN("turbo_rate"))", onIncrement: { step("turbo_rate", 1, 1, 30) }, onDecrement: { step("turbo_rate", -1, 1, 30) })
                    Stepper("\(T("Macro pause between keys (ms)")): \(Model.setN("macro_delay"))", onIncrement: { step("macro_delay", 10, 0, 2000) }, onDecrement: { step("macro_delay", -10, 0, 2000) })
                }
                Section(T("Backups")) {
                    Toggle(isOn: Binding(get: { Model.setB("backups") }, set: { Model.settings["backups"] = $0; st.saveQuiet() })) {
                        VStack(alignment: .leading) { Text(T("Automatic backups")); Text(T("Keeps the last 10 versions of your profiles. Restore with Import in the ☰ menu.")).font(.caption).foregroundStyle(.secondary) } }
                        .toggleStyle(.switch)
                    Button(T("Open backup folder")) { try? FileManager.default.createDirectory(at: Model.backups, withIntermediateDirectories: true); NSWorkspace.shared.open(Model.backups) }
                }
            }
        }.formStyle(.grouped)
    }
    func step(_ k: String, _ d: Int, _ lo: Int, _ hi: Int) { Model.settings[k] = max(lo, min(hi, Model.setN(k) + d)); st.saveQuiet() }
    func perm(_ title: String, _ sub: String, _ ok: Bool, _ open: @escaping () -> Void) -> some View {
        LabeledContent {
            if ok { Label(T("Allowed"), systemImage: "checkmark.circle.fill").foregroundStyle(.green) }
            else { Button(T("Allow…"), action: open) }
        } label: { VStack(alignment: .leading) { Text(title); Text(sub).font(.caption).foregroundStyle(.secondary) } }
    }
}

func applyTheme() {
    switch Model.setS("theme") {
    case "dark": NSApp.appearance = NSAppearance(named: .darkAqua)
    case "light": NSApp.appearance = NSAppearance(named: .aqua)
    default: NSApp.appearance = nil
    }
}

enum Perm {
    static func openAccessibility() {
        _ = Engine.accessibilityOK(prompt: true)
        NSWorkspace.shared.open(URL(string: "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility")!)
    }
    static func openInputMonitoring() {
        _ = IOHIDRequestAccess(kIOHIDRequestTypeListenEvent)
        NSWorkspace.shared.open(URL(string: "x-apple.systempreferences:com.apple.preference.security?Privacy_ListenEvent")!)
    }
}

// start at login: a LaunchAgent (works for apps outside the App Store, no extra permission)
enum Login {
    static let plist = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Library/LaunchAgents/io.github.dazfasta.Hypermouse.plist")
    static var on: Bool {
        get { FileManager.default.fileExists(atPath: plist.path) }
        set {
            if newValue {
                let exe = Bundle.main.executablePath ?? CommandLine.arguments[0]
                let d: Dict = ["Label": "io.github.dazfasta.Hypermouse", "ProgramArguments": [exe, "--background"], "RunAtLoad": true, "ProcessType": "Interactive"]
                try? FileManager.default.createDirectory(at: plist.deletingLastPathComponent(), withIntermediateDirectories: true)
                (d as NSDictionary).write(to: plist, atomically: true)
            } else { try? FileManager.default.removeItem(at: plist) }
        }
    }
}

// ---------- menu bar ----------
final class MenuBar: NSObject {
    static let shared = MenuBar()
    var item: NSStatusItem!
    var lastShown: String?
    func setup() {
        item = NSStatusBar.system.statusItem(withLength: NSStatusItem.squareLength)
        let img = NSImage(systemSymbolName: "computermouse.fill", accessibilityDescription: "Hypermouse"); img?.isTemplate = true
        item.button?.image = img
        build()
    }
    func build() {
        let m = NSMenu()
        let p = Engine.active.flatMap { $0 < Model.profiles.count ? Model.profiles[$0] : nil }
        let title = !Engine.enabled ? T("Mouse bindings are OFF") : p == nil ? T("No profile active") : Tr.f("Active: {}", J.s(p!["name"]) ?? "")
        let a = NSMenuItem(title: title, action: nil, keyEquivalent: ""); a.isEnabled = false; m.addItem(a)
        m.addItem(.separator())
        let on = NSMenuItem(title: T("Mouse bindings on"), action: #selector(toggleAct), keyEquivalent: ""); on.target = self; on.state = Engine.enabled ? .on : .off; m.addItem(on)
        let nt = NSMenuItem(title: T("Profile notices"), action: #selector(notifyAct), keyEquivalent: ""); nt.target = self; nt.state = Model.setB("notify") ? .on : .off; m.addItem(nt)
        m.addItem(.separator())
        if let v = AppState.shared.newVer {
            let u = NSMenuItem(title: Tr.f("Hypermouse {} is available", v) + " – " + T("Update"), action: #selector(updateAct), keyEquivalent: ""); u.target = self
            u.toolTip = T("Downloads and installs the new version. Your profiles are kept."); u.isEnabled = !AppState.shared.updating; m.addItem(u)
        }
        let o = NSMenuItem(title: T("Open Hypermouse"), action: #selector(openAct), keyEquivalent: ""); o.target = self; m.addItem(o)
        let q = NSMenuItem(title: T("Quit Hypermouse"), action: #selector(quitAct), keyEquivalent: "q"); q.target = self; m.addItem(q)
        item.menu = m
        item.button?.appearsDisabled = !Engine.enabled
    }
    func refresh() { build() }
    @objc func toggleAct() { toggle() }
    @objc func notifyAct() { Model.settings["notify"] = !Model.setB("notify"); AppState.shared.saveQuiet(); build() }
    @objc func openAct() { AppDelegate.shared.showWindow() }
    @objc func updateAct() { AppDelegate.shared.showWindow(); AppState.shared.doUpdate() }
    @objc func quitAct() { Engine.releaseAll(); NSApp.terminate(nil) }
    func toggle() {
        Engine.enabled.toggle()
        if !Engine.enabled { Engine.releaseAll() }
        build(); AppState.shared.rev += 1
        if Engine.enabled { notify(T("Hypermouse ON"), T("Your mouse bindings are active again.")) }
        else { notify(T("Hypermouse OFF"), T("All mouse bindings are off. Press the shortcut again to turn them on.")) }
    }
    func notify(_ title: String, _ body: String) {
        let c = UNMutableNotificationContent(); c.title = title; c.body = body
        UNUserNotificationCenter.current().add(UNNotificationRequest(identifier: UUID().uuidString, content: c, trigger: nil))
    }
    func profileChanged(_ p: Dict?, _ app: AppId?) {
        build()
        guard app != nil else { return }
        let name = J.s(p?["name"])
        if name == nil { lastShown = nil; return }
        if name == lastShown { return }
        lastShown = name
        if Engine.enabled && Model.setB("notify") { notify(Tr.f("{} profile active", name!), T("Your mouse bindings for this program are on.")) }
    }
    func nextProfile() {
        let app = Engine.activeApp
        let keys = Set([Model.norm(app?.name), Model.norm(app?.bundle), Model.norm(app?.exe)].filter { !$0.isEmpty })
        var group = Model.profiles.indices.filter { !J.b(Model.profiles[$0]["everywhere"], false) &&
            (Model.profiles[$0]["apps"] as? [Any] ?? []).contains { keys.contains(Model.norm(J.s($0))) } }
        if group.isEmpty { group = Model.profiles.indices.filter { J.b(Model.profiles[$0]["everywhere"], false) } }
        if group.count < 2 { notify("Hypermouse", T("There is only one profile for this program.")); return }
        let cur = group.firstIndex { !J.b(Model.profiles[$0]["off"], false) } ?? -1
        let nxt = group[(cur + 1) % group.count]
        for i in group { Model.profiles[i]["off"] = i == nxt ? nil : true }
        AppState.shared.saveQuiet(); Engine.reload(); build()
        notify(Tr.f("{} profile active", J.s(Model.profiles[nxt]["name"]) ?? ""), T("Switched profile."))
    }
}

// ---------- app ----------
final class AppDelegate: NSObject, NSApplicationDelegate, NSWindowDelegate {
    static let shared = AppDelegate()
    var window: NSWindow?
    func applicationDidFinishLaunching(_ n: Notification) {
        applyTheme()
        MenuBar.shared.setup()
        UNUserNotificationCenter.current().requestAuthorization(options: [.alert]) { _, _ in }
        Engine.onSeen = { src in AppState.shared.seenButton(src) }
        Engine.onProfile = { p, app in DispatchQueue.main.async { MenuBar.shared.profileChanged(p, app) } }
        Engine.onNextProfile = { MenuBar.shared.nextProfile() }
        Hotkey.action = { MenuBar.shared.toggle() }
        Hotkey.register(Model.setS("stop_key"))
        Keypad.shared.enabled = Set((Model.settings["keypads"] as? [Any] ?? []).compactMap { $0 as? String })
        Keypad.shared.disabled = Set((Model.settings["keypads_off"] as? [Any] ?? []).compactMap { $0 as? String })
        Keypad.shared.onAuto = { id in
            Model.settings["keypads"] = Array(Keypad.shared.enabled); AppState.shared.saveQuiet()
            AppState.shared.show(Tr.f("Found mouse: {}", id))
        }
        Keypad.shared.start()
        if !Engine.start() {
            _ = Engine.accessibilityOK(prompt: true)
            // start as soon as permission is given
            Timer.scheduledTimer(withTimeInterval: 1.5, repeats: true) { t in
                if Engine.accessibilityOK(prompt: false) && Engine.start() { t.invalidate(); AppState.shared.trusted = true; MenuBar.shared.build() }
            }
        }
        if TestMode.selftest { TestMode.run(); return }
        if !TestMode.active {
            AppState.shared.checkUpdate(force: false)
            Timer.scheduledTimer(withTimeInterval: 3 * 3600, repeats: true) { _ in AppState.shared.checkUpdate(force: false) }
        }
        if !CommandLine.arguments.contains("--background") { showWindow() }
        if let d = TestMode.shotsDir { TestMode.shots(d) }
        if let d = TestMode.updateDir { TestMode.testUpdate(d) }
    }
    func showWindow() {
        if window == nil {
            let w = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 980, height: 720), styleMask: [.titled, .closable, .miniaturizable, .resizable, .fullSizeContentView],
                             backing: .buffered, defer: false)
            w.title = "Hypermouse"; w.isReleasedWhenClosed = false; w.center(); w.delegate = self
            w.contentView = NSHostingView(rootView: ContentView())
            w.setFrameAutosaveName("HypermouseMain")
            window = w
        }
        NSApp.setActivationPolicy(.regular)
        window?.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
    }
    func windowWillClose(_ n: Notification) { NSApp.setActivationPolicy(.accessory) }   // keep running in the menu bar
    func applicationShouldHandleReopen(_ s: NSApplication, hasVisibleWindows: Bool) -> Bool { showWindow(); return true }
    func applicationShouldTerminateAfterLastWindowClosed(_ s: NSApplication) -> Bool { false }
}

@main
enum Main {
    static func main() {
        if CommandLine.arguments.contains("--debug") || TestMode.active { Dbg.on = true }
        Model.load()
        // only one Hypermouse at a time
        let me = ProcessInfo.processInfo.processIdentifier
        if !TestMode.active, let other = NSRunningApplication.runningApplications(withBundleIdentifier: "io.github.dazfasta.Hypermouse").first(where: { $0.processIdentifier != me }) {
            other.activate(options: [])
            DistributedNotificationCenter.default().postNotificationName(.init("io.github.dazfasta.Hypermouse.show"), object: nil, deliverImmediately: true)
            return
        }
        let app = NSApplication.shared
        app.setActivationPolicy(.accessory)
        app.delegate = AppDelegate.shared
        DistributedNotificationCenter.default().addObserver(forName: .init("io.github.dazfasta.Hypermouse.show"), object: nil, queue: .main) { _ in AppDelegate.shared.showWindow() }
        app.run()
    }
}

// ---------- updates: asks GitHub at most every 3 hours (cached), so it costs nothing on a slow computer ----------
struct UpdateError: LocalizedError { let m: String; var errorDescription: String? { m } }
enum Updater {
    static let repo = "Dazfasta/hypermouse"
    static var cache: URL { Model.dir.appendingPathComponent("update.json") }
    static func parts(_ s: String) -> [Int] { s.trimmingCharacters(in: CharacterSet(charactersIn: "v ")).split(separator: ".").map { Int($0) ?? 0 } }
    static func isNewer(_ a: String, than b: String) -> Bool {
        let x = parts(a), y = parts(b)
        for i in 0..<max(x.count, y.count) {
            let p = i < x.count ? x[i] : 0, q = i < y.count ? y[i] : 0
            if p != q { return p > q }
        }
        return false
    }
    /// blocking – call off the main thread
    static func fetch(_ url: String, timeout: Double) -> Data? {
        var r = URLRequest(url: URL(string: url)!, timeoutInterval: timeout)
        r.setValue("Hypermouse", forHTTPHeaderField: "User-Agent")
        r.setValue("application/vnd.github+json", forHTTPHeaderField: "Accept")
        let sem = DispatchSemaphore(value: 0); var out: Data?
        URLSession.shared.dataTask(with: r) { d, resp, _ in
            if (resp as? HTTPURLResponse)?.statusCode == 200 { out = d }
            sem.signal()
        }.resume()
        sem.wait(); return out
    }
    /// -> the newest version on GitHub if it is newer than this one, else nil
    static func check(force: Bool) -> String? {
        var c = ((try? JSONSerialization.jsonObject(with: Data(contentsOf: cache))) as? [String: Any]) ?? [:]
        let now = Date().timeIntervalSince1970
        if force || now - ((c["at"] as? Double) ?? 0) > 3 * 3600 {
            if let d = fetch("https://api.github.com/repos/\(repo)/releases/latest", timeout: 8),
               let j = (try? JSONSerialization.jsonObject(with: d)) as? [String: Any], let tag = j["tag_name"] as? String {
                c = ["at": now, "latest": tag.trimmingCharacters(in: CharacterSet(charactersIn: "v"))]
            } else { c["at"] = now - 2 * 3600 }   // offline: try again in an hour
            try? FileManager.default.createDirectory(at: Model.dir, withIntermediateDirectories: true)
            if let d = try? JSONSerialization.data(withJSONObject: c) { try? d.write(to: cache) }
        }
        if let l = c["latest"] as? String, !l.isEmpty, isNewer(l, than: Model.version) { return l }
        return nil
    }
    /// Downloads Hypermouse-macOS.zip, unpacks it and starts a helper that swaps the app once this one has quit,
    /// then opens the new one. Throws (and changes nothing) if anything goes wrong before the swap.
    static func install(_ ver: String) throws {
        let fm = FileManager.default, app = Bundle.main.bundleURL
        guard app.pathExtension == "app" else { throw UpdateError(m: "Hypermouse is not running from Hypermouse.app") }
        let parent = app.deletingLastPathComponent()
        guard fm.isWritableFile(atPath: parent.path) else { throw UpdateError(m: "No permission to write to \(parent.path)") }
        let tmp = fm.temporaryDirectory.appendingPathComponent("hypermouse-update-\(ver)")
        try? fm.removeItem(at: tmp)
        try fm.createDirectory(at: tmp, withIntermediateDirectories: true)
        guard let data = fetch("https://github.com/\(repo)/releases/download/v\(ver)/Hypermouse-macOS.zip", timeout: 120), data.count > 100_000
        else { throw UpdateError(m: "The download did not work") }
        let zip = tmp.appendingPathComponent("Hypermouse-macOS.zip"), x = tmp.appendingPathComponent("x")
        try data.write(to: zip)
        let un = Process(); un.executableURL = URL(fileURLWithPath: "/usr/bin/ditto"); un.arguments = ["-x", "-k", zip.path, x.path]
        try un.run(); un.waitUntilExit()
        let neu = x.appendingPathComponent("Hypermouse.app")
        guard un.terminationStatus == 0, fm.fileExists(atPath: neu.appendingPathComponent("Contents/MacOS/Hypermouse").path)
        else { throw UpdateError(m: "The download is damaged") }
        func q(_ s: String) -> String { "'" + s.replacingOccurrences(of: "'", with: "'\\''") + "'" }
        let old = tmp.appendingPathComponent("old.app")
        let sh = "while kill -0 \(ProcessInfo.processInfo.processIdentifier) 2>/dev/null; do sleep 0.3; done; " +
            "if mv \(q(app.path)) \(q(old.path)); then mv \(q(neu.path)) \(q(app.path)) || mv \(q(old.path)) \(q(app.path)); fi; " +
            "xattr -dr com.apple.quarantine \(q(app.path)) 2>/dev/null; open \(q(app.path)); rm -rf \(q(tmp.path))"
        let p = Process(); p.executableURL = URL(fileURLWithPath: "/bin/sh"); p.arguments = ["-c", sh]
        try p.run()
    }
}
