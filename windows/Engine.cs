// Hypermouse for Windows – the engine: catches mouse buttons, sends keys, runs macros/turbo/etc.
using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;

static class Native {
    public const int WH_MOUSE_LL = 14;
    public delegate IntPtr HookProc(int code, IntPtr wParam, IntPtr lParam);
    [DllImport("user32.dll", SetLastError = true)] public static extern IntPtr SetWindowsHookEx(int id, HookProc fn, IntPtr mod, uint thread);
    [DllImport("user32.dll")] public static extern bool UnhookWindowsHookEx(IntPtr h);
    [DllImport("user32.dll")] public static extern IntPtr CallNextHookEx(IntPtr h, int code, IntPtr w, IntPtr l);
    [DllImport("kernel32.dll")] public static extern IntPtr GetModuleHandle(string name);
    [StructLayout(LayoutKind.Sequential)] public struct POINT { public int x, y; }
    [StructLayout(LayoutKind.Sequential)] public struct MSLLHOOKSTRUCT { public POINT pt; public uint mouseData, flags, time; public IntPtr extra; }

    [StructLayout(LayoutKind.Sequential)] public struct MOUSEINPUT { public int dx, dy; public uint mouseData, dwFlags, time; public IntPtr extra; }
    [StructLayout(LayoutKind.Sequential)] public struct KEYBDINPUT { public ushort wVk, wScan; public uint dwFlags, time; public IntPtr extra; }
    [StructLayout(LayoutKind.Explicit)] public struct InputUnion { [FieldOffset(0)] public MOUSEINPUT mi; [FieldOffset(0)] public KEYBDINPUT ki; }
    [StructLayout(LayoutKind.Sequential)] public struct INPUT { public uint type; public InputUnion u; }
    [DllImport("user32.dll", SetLastError = true)] public static extern uint SendInput(uint n, INPUT[] inputs, int size);
    [DllImport("user32.dll")] public static extern bool LockWorkStation();

    public delegate void WinEventProc(IntPtr hook, uint ev, IntPtr hwnd, int obj, int child, uint thread, uint time);
    [DllImport("user32.dll")] public static extern IntPtr SetWinEventHook(uint min, uint max, IntPtr mod, WinEventProc fn, uint pid, uint tid, uint flags);
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr hwnd, out uint pid);
    [DllImport("kernel32.dll")] public static extern IntPtr OpenProcess(uint access, bool inherit, uint pid);
    [DllImport("kernel32.dll")] public static extern bool CloseHandle(IntPtr h);
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode)] public static extern bool QueryFullProcessImageName(IntPtr h, uint flags, StringBuilder name, ref uint size);
    [DllImport("user32.dll")] public static extern short GetKeyState(int vk);
    [DllImport("user32.dll")] public static extern short GetAsyncKeyState(int vk);
    [DllImport("user32.dll")] public static extern bool RegisterHotKey(IntPtr hwnd, int id, uint mods, uint vk);
    [DllImport("user32.dll")] public static extern bool UnregisterHotKey(IntPtr hwnd, int id);
    [DllImport("dwmapi.dll")] public static extern int DwmSetWindowAttribute(IntPtr hwnd, int attr, ref int value, int size);

    public static string ExeOf(IntPtr hwnd) {
        uint pid; GetWindowThreadProcessId(hwnd, out pid);
        if (pid == 0) return null;
        IntPtr h = OpenProcess(0x1000, false, pid);  // PROCESS_QUERY_LIMITED_INFORMATION
        if (h == IntPtr.Zero) return null;
        try {
            var sb = new StringBuilder(1024); uint n = 1024;
            return QueryFullProcessImageName(h, 0, sb, ref n) ? Path.GetFileName(sb.ToString()) : null;
        } finally { CloseHandle(h); }
    }
}

// Sends keys and mouse buttons.
static class Out {
    const uint KEYUP = 0x2, SCANCODE = 0x8, EXTENDED = 0x1, UNICODE = 0x4;
    static void Send(Native.INPUT[] a) { if (a.Length > 0) Native.SendInput((uint)a.Length, a, Marshal.SizeOf(typeof(Native.INPUT))); }
    static Native.INPUT Key(KeyDef k, bool up) {
        var i = new Native.INPUT { type = 1 };
        if (k.VkOnly) { i.u.ki.wVk = k.Vk; i.u.ki.dwFlags = (up ? KEYUP : 0) | EXTENDED; }
        else {
            i.u.ki.wVk = 0; i.u.ki.wScan = k.Sc;
            i.u.ki.dwFlags = SCANCODE | (k.Ext ? EXTENDED : 0) | (up ? KEYUP : 0);
        }
        return i;
    }
    static Native.INPUT Mouse(string btn, bool up) {
        var i = new Native.INPUT { type = 0 };
        uint f = 0, data = 0;
        switch (btn) {
            case "BTN_LEFT": f = up ? 0x4u : 0x2u; break;
            case "BTN_RIGHT": f = up ? 0x10u : 0x8u; break;
            case "BTN_MIDDLE": f = up ? 0x40u : 0x20u; break;
            case "BTN_SIDE": f = up ? 0x100u : 0x80u; data = 1; break;
            case "BTN_EXTRA": f = up ? 0x100u : 0x80u; data = 2; break;
        }
        i.u.mi.dwFlags = f; i.u.mi.mouseData = data; i.u.mi.extra = Engine.Marker;
        return i;
    }
    public static void Down(string name) {
        if (name.StartsWith("BTN_")) { Send(new[] { Mouse(name, false) }); return; }
        KeyDef k; if (Keys2.ByName.TryGetValue(name, out k)) Send(new[] { Key(k, false) });
    }
    public static void Up(string name) {
        if (name.StartsWith("BTN_")) { Send(new[] { Mouse(name, true) }); return; }
        KeyDef k; if (Keys2.ByName.TryGetValue(name, out k)) Send(new[] { Key(k, true) });
    }
    public static void ComboDown(string combo) {
        if (combo == "Super-KEY_L") return;  // Windows does not allow sending Win+L – handled as LockWorkStation
        foreach (var k in Keys2.ComboKeys(combo)) Down(k);
    }
    public static void ComboUp(string combo) {
        if (combo == "Super-KEY_L") { Native.LockWorkStation(); return; }
        var ks = Keys2.ComboKeys(combo); ks.Reverse();
        foreach (var k in ks) Up(k);
    }
    public static void Tap(string combo) { ComboDown(combo); Thread.Sleep(8); ComboUp(combo); }
    public static void Type(string text) {
        foreach (char ch in text.Replace("\r", "")) {
            if (ch == '\n') { Tap("KEY_ENTER"); continue; }
            var a = new Native.INPUT[2];
            for (int j = 0; j < 2; j++) { a[j].type = 1; a[j].u.ki.wScan = ch; a[j].u.ki.dwFlags = UNICODE | (j == 1 ? KEYUP : 0); }
            Send(a); Thread.Sleep(4);
        }
    }
}

// The free Interception driver (oblitum/Interception) lets us tell an MMO mouse's side keypad apart from
// the real keyboard. Optional: without interception.dll + driver, only normal mouse buttons are used.
static class Intercept {
    [UnmanagedFunctionPointer(CallingConvention.Cdecl)] public delegate int Predicate(int device);
    [StructLayout(LayoutKind.Sequential)] public struct KeyStroke { public ushort code, state; public uint information; }
    [DllImport("interception.dll", CallingConvention = CallingConvention.Cdecl)] static extern IntPtr interception_create_context();
    [DllImport("interception.dll", CallingConvention = CallingConvention.Cdecl)] static extern void interception_destroy_context(IntPtr ctx);
    [DllImport("interception.dll", CallingConvention = CallingConvention.Cdecl)] static extern void interception_set_filter(IntPtr ctx, Predicate p, ushort filter);
    [DllImport("interception.dll", CallingConvention = CallingConvention.Cdecl)] static extern int interception_wait_with_timeout(IntPtr ctx, uint ms);
    [DllImport("interception.dll", CallingConvention = CallingConvention.Cdecl)] static extern int interception_receive(IntPtr ctx, int dev, ref KeyStroke s, uint n);
    [DllImport("interception.dll", CallingConvention = CallingConvention.Cdecl)] static extern int interception_send(IntPtr ctx, int dev, ref KeyStroke s, uint n);
    [DllImport("interception.dll", CallingConvention = CallingConvention.Cdecl, CharSet = CharSet.Unicode)]
    static extern uint interception_get_hardware_id(IntPtr ctx, int dev, StringBuilder buf, uint size);

    static IntPtr ctx = IntPtr.Zero;
    static Predicate keyboards = d => (d >= 1 && d <= 10) ? 1 : 0;  // kept alive (used by native code)
    static volatile bool running;
    public static string Status = "missing";   // missing | nodriver | ok
    public static readonly HashSet<string> Enabled = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
    public static Action<string> DeviceSeen;
    public static Action<string> AutoEnabled;
    public static readonly HashSet<string> MouseVidPids = new HashSet<string>();
    public static readonly HashSet<string> Disabled = new HashSet<string>(StringComparer.OrdinalIgnoreCase);   // switched off by the user
    static string VidPid(string id) {
        string u = id.ToUpperInvariant(); int v = u.IndexOf("VID_"), p = u.IndexOf("PID_");
        return v >= 0 && p >= 0 && v + 8 <= u.Length && p + 8 <= u.Length ? u.Substring(v, 8) + "&" + u.Substring(p, 8) : null;
    }
    static readonly Dictionary<int, string> ids = new Dictionary<int, string>();

    [DllImport("kernel32.dll", CharSet = CharSet.Unicode)] static extern IntPtr LoadLibrary(string path);
    public static string DllPath() {
        foreach (var d in new[] { AppDomain.CurrentDomain.BaseDirectory, Model.Dir }) {
            string f = Path.Combine(d, "interception.dll");
            if (File.Exists(f)) return f;
        }
        return null;
    }
    public static void Start() {
        string dll = DllPath();
        if (dll == null) { Status = "missing"; return; }
        LoadLibrary(dll);   // so [DllImport("interception.dll")] finds it wherever it is
        try { ctx = interception_create_context(); } catch (Exception) { Status = "missing"; return; }
        if (ctx == IntPtr.Zero) { Status = "nodriver"; Dbg.W("interception: no driver"); return; }
        Status = "ok"; running = true;
        // a keyboard device with the same VID/PID as a mouse is that mouse's button keypad -> switch it on by itself
        // (not wireless receivers that also serve a real keyboard)
        var receivers = new[] { "VID_046D&PID_C52B", "VID_046D&PID_C534", "VID_046D&PID_C548", "VID_046D&PID_C52F", "VID_046D&PID_C531",
                                "VID_046D&PID_C539", "VID_046D&PID_C53A", "VID_046D&PID_C541", "VID_046D&PID_C545", "VID_046D&PID_C547" };
        for (int m = 11; m <= 20; m++) {
            string id = Id(m).ToUpperInvariant(); string vp = VidPid(id);
            if (id.StartsWith("DEVICE") || vp == null || receivers.Contains(vp)) continue;
            MouseVidPids.Add(vp);
        } Dbg.W("interception ok, enabled: " + string.Join(", ", Enabled));
        interception_set_filter(ctx, keyboards, 0xFFFF);
        var t = new Thread(Loop) { IsBackground = true, Priority = ThreadPriority.Highest, Name = "interception" };
        t.Start();
    }
    public static void Stop() { running = false; }
    static string Id(int dev) {
        string s;
        if (ids.TryGetValue(dev, out s)) return s;
        var sb = new StringBuilder(500);
        uint n = interception_get_hardware_id(ctx, dev, sb, 1000);
        s = n > 0 ? sb.ToString() : "device" + dev;
        ids[dev] = s; return s;
    }
    static void Loop() {
        var st = new KeyStroke();
        while (running) {
            int dev = interception_wait_with_timeout(ctx, 250);
            if (dev <= 0) continue;
            if (interception_receive(ctx, dev, ref st, 1) <= 0) continue;
            bool handled = false;
            try {
                string id = Id(dev);
                Dbg.W("keypad " + id + " code " + st.code.ToString("X2") + " state " + st.state + " enabled " + Enabled.Contains(id));
                if (DeviceSeen != null && (st.state & 1) == 0) DeviceSeen(id);
                if (!Enabled.Contains(id) && !Disabled.Contains(id) && MouseVidPids.Contains(VidPid(id) ?? "-")) {
                    Enabled.Add(id); if (AutoEnabled != null) AutoEnabled(id);
                }
                if (Enabled.Contains(id)) {
                    bool ext = (st.state & 0x2) != 0;
                    KeyDef k;
                    if ((st.state & 0x4) == 0 && Keys2.ByScan.TryGetValue(st.code | (ext ? 0x100 : 0), out k) && !Keys2.Modifiers.Contains(k.Name))
                        handled = Engine.OnSource(k.Name, (st.state & 1) == 0);
                }
            } catch (Exception) { handled = false; }   // never lose a keystroke because of a bug
            if (!handled) interception_send(ctx, dev, ref st, 1);
        }
        interception_destroy_context(ctx);
    }
    public static string Pretty(string id) {
        // HID\VID_1532&PID_00A8&MI_01 -> "Razer (1532:00A8)"
        string u = id.ToUpperInvariant();
        string vid = Between(u, "VID_", 4), pid = Between(u, "PID_", 4);
        var vendors = new Dictionary<string, string> { {"1532", "Razer"}, {"046D", "Logitech"}, {"1B1C", "Corsair"}, {"1038", "SteelSeries"},
            {"0B05", "ASUS"}, {"258A", "Redragon"}, {"1E7D", "ROCCAT"}, {"3367", "Endgame Gear"}, {"093A", "Pixart"} };
        string v;
        if (vid == null) return id;
        return (vendors.TryGetValue(vid, out v) ? v : "USB") + " (" + vid + ":" + (pid ?? "?") + ")";
    }
    static string Between(string s, string key, int len) {
        int i = s.IndexOf(key); return i >= 0 && i + key.Length + len <= s.Length ? s.Substring(i + key.Length, len) : null;
    }
}

static class Dbg {
    public static string File_;   // set with --debug: %TEMP%\hypermouse-debug.log
    static readonly object g = new object();
    public static void W(string s) {
        if (File_ == null) return;
        lock (g) try { File.AppendAllText(File_, DateTime.Now.ToString("HH:mm:ss.fff") + " " + s + "\r\n"); } catch (Exception) { }
    }
}

class Running { public string Kind; public object Value; public volatile bool Stop; public bool HoldFired; }

static class Engine {
    public static readonly IntPtr Marker = new IntPtr(0x484D5345);  // "HMSE": our own injected mouse events
    public static volatile bool Enabled = true;
    public static bool AllowInjected;
    public static Action<string> ButtonSeen;       // src (for the GUI)
    public static Action<Dictionary<string, object>, string> ProfileChanged;   // new active profile, exe
    public static Action NextProfileRequested;
    public static Dictionary<string, object> Active;
    public static string ActiveExe = "";
    static bool shiftHeld;
    static readonly Dictionary<string, Running> held = new Dictionary<string, Running>();
    static readonly HashSet<string> toggled = new HashSet<string>();
    static readonly BlockingCollection<Action> work = new BlockingCollection<Action>();
    static IntPtr hook = IntPtr.Zero, winHook = IntPtr.Zero;
    static Native.HookProc hookProc;
    static Native.WinEventProc winProc;
    static readonly object gate = new object();

    public static void Start() {
        var t = new Thread(() => { foreach (var a in work.GetConsumingEnumerable()) { try { a(); } catch (Exception) { } } }) { IsBackground = true, Name = "actions" };
        t.Start();
        hookProc = MouseHook;
        hook = Native.SetWindowsHookEx(Native.WH_MOUSE_LL, hookProc, Native.GetModuleHandle(null), 0);
        winProc = (h, e, hwnd, o, c, th, tm) => UpdateForeground(hwnd);
        winHook = Native.SetWinEventHook(3, 3, IntPtr.Zero, winProc, 0, 0, 0);   // EVENT_SYSTEM_FOREGROUND, out of context
        UpdateForeground();
        // safety net: some window switches send no event (or a passing empty window)
        poll = new System.Threading.Timer(_ => { try { UpdateForeground(); } catch (Exception) { } }, null, 1000, 1000);
    }
    static System.Threading.Timer poll;
    public static void Shutdown() {
        ReleaseAll();
        if (hook != IntPtr.Zero) Native.UnhookWindowsHookEx(hook);
        Intercept.Stop();
    }

    public static void UpdateForeground() { UpdateForeground(IntPtr.Zero); }
    public static void UpdateForeground(IntPtr hwnd) {
        if (hwnd == IntPtr.Zero) hwnd = Native.GetForegroundWindow();
        string exe = Native.ExeOf(hwnd);
        if (string.IsNullOrEmpty(exe)) return;   // passing state during a switch – keep the current profile
        if (exe == ActiveExe) return;
        Dbg.W("foreground " + exe);
        // in Hypermouse's own window the buttons only light up (so you can find them) and do nothing else
        bool self = exe.Equals("Hypermouse.exe", StringComparison.OrdinalIgnoreCase);
        Dictionary<string, object> p;
        lock (gate) {
            ActiveExe = exe;
            p = self ? null : Model.ProfileFor(exe);
            if (p == Active) return;
        }
        ReleaseAll();
        lock (gate) { Active = p; shiftHeld = false; }
        if (ProfileChanged != null) ProfileChanged(p, exe);
    }
    public static void Reload() {
        ReleaseAll();
        lock (gate) { Active = Model.ProfileFor(ActiveExe); shiftHeld = false; }
    }

    static IntPtr MouseHook(int code, IntPtr w, IntPtr l) {
        if (code >= 0) {
            var m = (Native.MSLLHOOKSTRUCT)Marshal.PtrToStructure(l, typeof(Native.MSLLHOOKSTRUCT));
            if (((m.flags & 1) == 0 || AllowInjected) && m.extra != Marker) {   // not injected (and never our own)
                int msg = w.ToInt32(); string src = null; bool down = true, wheel = false;
                short hi = (short)(m.mouseData >> 16);
                switch (msg) {
                    case 0x207: src = "BTN_MIDDLE"; break;
                    case 0x208: src = "BTN_MIDDLE"; down = false; break;
                    case 0x20B: src = hi == 1 ? "BTN_SIDE" : "BTN_EXTRA"; break;
                    case 0x20C: src = hi == 1 ? "BTN_SIDE" : "BTN_EXTRA"; down = false; break;
                    case 0x20A: src = hi > 0 ? "XUpScroll" : "XDownScroll"; wheel = true; break;
                    case 0x20E: src = hi > 0 ? "XRightScroll" : "XLeftScroll"; wheel = true; break;
                }
                if (src != null) {
                    bool handled;
                    try {
                        if (wheel) { handled = OnSource(src, true); if (handled) OnSource(src, false); }
                        else handled = OnSource(src, down);
                    } catch (Exception) { handled = false; }
                    if (handled) return new IntPtr(1);
                }
            }
        }
        return Native.CallNextHookEx(hook, code, w, l);
    }

    // Called from the mouse hook and the Interception thread. Must be quick. -> true = swallow the event
    public static bool OnSource(string src, bool down) {
        if (ButtonSeen != null && down) ButtonSeen(src);
        Dbg.W("source " + src + (down ? " down" : " up") + " enabled " + Enabled + " profile " + (Active != null ? Model.Name(Active) : "-"));
        if (!Enabled) return false;
        Running r;
        lock (gate) {
            if (!down) {
                if (!held.TryGetValue(src, out r)) return false;
                held.Remove(src);
            } else {
                if (held.ContainsKey(src)) return true;   // key auto-repeat of a side button
                var p = Active;
                if (p == null) return false;
                string hs = J.S(J.Get(p, "shift_btn"));
                if (!string.IsNullOrEmpty(hs) && hs == src) {
                    shiftHeld = true;
                    held[src] = new Running { Kind = "shift" };
                    return true;
                }
                var binds = J.D(J.Get(p, shiftHeld ? "binds_shift" : "binds"));
                object v = J.Get(binds, src);
                string t = J.Type(v);
                if (t == null) return false;
                r = new Running { Kind = t, Value = v };
                held[src] = r;
            }
        }
        if (down) Press(src, r); else Release(src, r);
        return true;
    }

    static string SimpleCombo(object v, string src) {
        if (J.S(v) == "self") return src;
        if (J.S(v) != null) return J.S(v);
        var d = J.D(v);
        if (d == null) return null;
        string t = J.S(J.Get(d, "type"));
        if (t == "action") { var a = Model.Action(J.S(J.Get(d, "id"))); return a != null ? a[2] : null; }
        if (t == "click") { var c = Model.Click(J.S(J.Get(d, "click"))); return c != null ? c[2] : null; }
        return null;
    }
    static void PressSimple(object v, string src) {
        string c = SimpleCombo(v, src);
        if (c == null) return;
        var d = J.D(v);
        if (d != null && J.S(J.Get(d, "click")) == "double") { Out.Tap(c); Thread.Sleep(30); Out.Tap(c); return; }
        Out.ComboDown(c);
    }
    static void ReleaseSimple(object v, string src) {
        var d = J.D(v);
        if (d != null && J.S(J.Get(d, "click")) == "double") return;
        string c = SimpleCombo(v, src); if (c != null) Out.ComboUp(c);
    }

    static void Press(string src, Running r) {
        var d = J.D(r.Value);
        switch (r.Kind) {
            case "key": case "action": case "click":
                work.Add(() => PressSimple(r.Value, src)); break;
            case "text": { string tx = J.S(J.Get(d, "text")) ?? ""; work.Add(() => Out.Type(tx)); break; }
            case "disable": break;
            case "toggle": {
                string combo = J.S(J.Get(d, "key")); if (string.IsNullOrEmpty(combo)) break;
                string id = src + "|" + combo;
                bool on; lock (gate) { on = toggled.Contains(id); if (on) toggled.Remove(id); else toggled.Add(id); }
                work.Add(() => { if (on) Out.ComboUp(combo); else Out.ComboDown(combo); });
                break;
            }
            case "nextprofile": if (NextProfileRequested != null) NextProfileRequested(); break;
            case "script": {
                string cmd = J.S(J.Get(d, "command")); if (string.IsNullOrEmpty(cmd)) break;
                work.Add(() => {
                    var psi = new ProcessStartInfo("cmd.exe", "/c " + cmd) { UseShellExecute = false, CreateNoWindow = true };
                    Process.Start(psi);
                });
                break;
            }
            case "macro": {
                var steps = (J.L(J.Get(d, "steps")) ?? new List<object>()).Select(x => J.S(x)).Where(x => x != null).ToList();
                var delays = J.L(J.Get(d, "delays"));
                long delay = J.N(J.Get(d, "delay"), 0);
                work.Add(() => {
                    for (int j = 0; j < steps.Count; j++) {
                        if (j > 0) {
                            long ms = delays != null && j - 1 < delays.Count ? J.N(delays[j - 1], delay) : delay;
                            if (ms > 0) Thread.Sleep((int)Math.Min(ms, 5000));
                        }
                        Out.Tap(steps[j]);
                    }
                });
                break;
            }
            case "turbo": {
                string combo = J.S(J.Get(d, "key")); if (string.IsNullOrEmpty(combo)) break;
                int rate = (int)Math.Max(1, Math.Min(30, J.N(J.Get(d, "rate"), 10)));
                var t = new Thread(() => {
                    var sw = Stopwatch.StartNew(); long n = 0;
                    while (!r.Stop) {
                        Out.ComboDown(combo); Thread.Sleep(Math.Min(15, 400 / rate)); Out.ComboUp(combo);
                        n++;
                        long wait = n * 1000 / rate - sw.ElapsedMilliseconds;
                        while (wait > 0 && !r.Stop) { Thread.Sleep((int)Math.Min(wait, 10)); wait = n * 1000 / rate - sw.ElapsedMilliseconds; }
                    }
                }) { IsBackground = true };
                t.Start();
                break;
            }
            case "taphold": {
                int ms = (int)Math.Max(50, J.N(J.Get(d, "ms"), 300));
                var hold = J.Get(d, "hold");
                var t = new Thread(() => {
                    var sw = Stopwatch.StartNew();
                    while (!r.Stop && sw.ElapsedMilliseconds < ms) Thread.Sleep(5);
                    lock (r) {
                        if (r.Stop) return;
                        r.HoldFired = true;
                    }
                    work.Add(() => PressSimple(hold, src));
                }) { IsBackground = true };
                t.Start();
                break;
            }
        }
    }

    static void Release(string src, Running r) {
        var d = J.D(r.Value);
        switch (r.Kind) {
            case "shift": lock (gate) shiftHeld = false; break;
            case "key": case "action": case "click":
                work.Add(() => ReleaseSimple(r.Value, src)); break;
            case "turbo": r.Stop = true; break;
            case "taphold": {
                bool fired;
                lock (r) { r.Stop = true; fired = r.HoldFired; }
                var hold = J.Get(d, "hold"); var tap = J.Get(d, "tap");
                if (fired) work.Add(() => ReleaseSimple(hold, src));
                else work.Add(() => { PressSimple(tap, src); Thread.Sleep(10); ReleaseSimple(tap, src); });
                break;
            }
        }
    }

    // let go of everything (profile switch, emergency stop, exit)
    public static void ReleaseAll() {
        List<KeyValuePair<string, Running>> hs; List<string> tg;
        lock (gate) { hs = held.ToList(); held.Clear(); tg = toggled.ToList(); toggled.Clear(); shiftHeld = false; }
        foreach (var kv in hs) {
            var r = kv.Value; r.Stop = true;
            if (r.Kind == "taphold") {
                bool fired; lock (r) fired = r.HoldFired;
                if (fired) { var hold = J.Get(J.D(r.Value), "hold"); string src = kv.Key; work.Add(() => ReleaseSimple(hold, src)); }
            } else if (r.Kind != "turbo") Release(kv.Key, r);
        }
        foreach (var id in tg) { string combo = id.Substring(id.IndexOf('|') + 1); work.Add(() => Out.ComboUp(combo)); }
    }

}
