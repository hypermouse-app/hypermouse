// Hypermouse for Windows – data model, JSON, translations and key table.
// Same profiles.json format as the Linux version, so profiles can be exported/imported between them.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;

static class Json {
    public static object Parse(string s) { int i = 0; object v = Val(s, ref i); return v; }
    static void Ws(string s, ref int i) { while (i < s.Length && char.IsWhiteSpace(s[i])) i++; }
    static object Val(string s, ref int i) {
        Ws(s, ref i);
        if (i >= s.Length) throw new FormatException("unexpected end");
        char c = s[i];
        if (c == '{') {
            var d = new Dictionary<string, object>(); i++; Ws(s, ref i);
            if (s[i] == '}') { i++; return d; }
            while (true) {
                Ws(s, ref i); string k = Str(s, ref i); Ws(s, ref i);
                if (s[i] != ':') throw new FormatException("expected :"); i++;
                d[k] = Val(s, ref i); Ws(s, ref i);
                if (s[i] == ',') { i++; continue; }
                if (s[i] == '}') { i++; return d; }
                throw new FormatException("expected , or }");
            }
        }
        if (c == '[') {
            var l = new List<object>(); i++; Ws(s, ref i);
            if (s[i] == ']') { i++; return l; }
            while (true) {
                l.Add(Val(s, ref i)); Ws(s, ref i);
                if (s[i] == ',') { i++; continue; }
                if (s[i] == ']') { i++; return l; }
                throw new FormatException("expected , or ]");
            }
        }
        if (c == '"') return Str(s, ref i);
        if (s.Substring(i).StartsWith("true")) { i += 4; return true; }
        if (s.Substring(i).StartsWith("false")) { i += 5; return false; }
        if (s.Substring(i).StartsWith("null")) { i += 4; return null; }
        int st = i;
        while (i < s.Length && "+-0123456789.eE".IndexOf(s[i]) >= 0) i++;
        string num = s.Substring(st, i - st);
        if (num.Length == 0) throw new FormatException("bad value at " + st);
        long lv;
        if (long.TryParse(num, NumberStyles.Integer, CultureInfo.InvariantCulture, out lv)) return lv;
        return double.Parse(num, CultureInfo.InvariantCulture);
    }
    static string Str(string s, ref int i) {
        if (s[i] != '"') throw new FormatException("expected string");
        i++; var sb = new StringBuilder();
        while (s[i] != '"') {
            if (s[i] == '\\') {
                i++; char e = s[i];
                switch (e) {
                    case 'n': sb.Append('\n'); break; case 't': sb.Append('\t'); break;
                    case 'r': sb.Append('\r'); break; case 'b': sb.Append('\b'); break; case 'f': sb.Append('\f'); break;
                    case 'u': sb.Append((char)Convert.ToInt32(s.Substring(i + 1, 4), 16)); i += 4; break;
                    default: sb.Append(e); break;
                }
                i++;
            } else sb.Append(s[i++]);
        }
        i++; return sb.ToString();
    }
    public static string Write(object v) { var sb = new StringBuilder(); W(sb, v, 0); sb.Append('\n'); return sb.ToString(); }
    static void W(StringBuilder sb, object v, int ind) {
        if (v == null) sb.Append("null");
        else if (v is bool) sb.Append((bool)v ? "true" : "false");
        else if (v is string) Q(sb, (string)v);
        else if (v is int || v is long) sb.Append(Convert.ToInt64(v).ToString(CultureInfo.InvariantCulture));
        else if (v is double || v is float || v is decimal) sb.Append(Convert.ToDouble(v).ToString("R", CultureInfo.InvariantCulture));
        else if (v is Dictionary<string, object>) {
            var d = (Dictionary<string, object>)v;
            if (d.Count == 0) { sb.Append("{}"); return; }
            sb.Append("{\n"); int n = 0;
            foreach (var kv in d) {
                sb.Append(' ', ind + 1); Q(sb, kv.Key); sb.Append(": "); W(sb, kv.Value, ind + 1);
                if (++n < d.Count) sb.Append(','); sb.Append('\n');
            }
            sb.Append(' ', ind); sb.Append('}');
        } else if (v is System.Collections.IList) {
            var l = (System.Collections.IList)v;
            if (l.Count == 0) { sb.Append("[]"); return; }
            sb.Append("[\n");
            for (int n = 0; n < l.Count; n++) {
                sb.Append(' ', ind + 1); W(sb, l[n], ind + 1);
                if (n + 1 < l.Count) sb.Append(','); sb.Append('\n');
            }
            sb.Append(' ', ind); sb.Append(']');
        } else Q(sb, v.ToString());
    }
    static void Q(StringBuilder sb, string s) {
        sb.Append('"');
        foreach (char c in s) {
            if (c == '"') sb.Append("\\\""); else if (c == '\\') sb.Append("\\\\");
            else if (c == '\n') sb.Append("\\n"); else if (c == '\r') sb.Append("\\r"); else if (c == '\t') sb.Append("\\t");
            else if (c < 0x20) sb.Append("\\u" + ((int)c).ToString("x4")); else sb.Append(c);
        }
        sb.Append('"');
    }
    public static object Clone(object v) { return Parse(Write(v)); }
}

// small helpers for the loosely typed JSON data
static class J {
    public static Dictionary<string, object> D(object o) { return o as Dictionary<string, object>; }
    public static List<object> L(object o) { return o as List<object>; }
    public static string S(object o) { return o as string; }
    public static long N(object o, long def) {
        if (o is long) return (long)o; if (o is int) return (int)o; if (o is double) return (long)(double)o;
        if (o is bool) return (bool)o ? 1 : 0; return def;
    }
    public static bool B(object o, bool def) { if (o is bool) return (bool)o; if (o == null) return def; return N(o, 0) != 0; }
    public static object Get(Dictionary<string, object> d, string k) { object v; return d != null && d.TryGetValue(k, out v) ? v : null; }
    public static string Type(object v) {
        var d = D(v); if (d != null) return S(Get(d, "type"));
        var s = S(v); return string.IsNullOrEmpty(s) ? null : "key";
    }
    public static Dictionary<string, object> Obj(params object[] kv) {
        var d = new Dictionary<string, object>();
        for (int i = 0; i + 1 < kv.Length; i += 2) d[(string)kv[i]] = kv[i + 1];
        return d;
    }
}

static class Tr {
    public static string Lang = "en";
    static Dictionary<string, int> index;
    public static void Set(string code) {
        if (string.IsNullOrEmpty(code) || code == "system") {
            var c = CultureInfo.CurrentUICulture;
            code = c.Name.Replace('-', '_');
            if (!Strings.Langs.ContainsKey(code)) code = c.TwoLetterISOLanguageName;
        }
        Lang = Strings.Langs.ContainsKey(code) ? code : "en";
    }
    public static string T(string s) {
        if (index == null) { index = new Dictionary<string, int>(); for (int i = 0; i < Strings.Keys.Length; i++) index[Strings.Keys[i]] = i; }
        if (Lang == "en") return s;
        int ix; string[] arr;
        if (index.TryGetValue(s, out ix) && Strings.Langs.TryGetValue(Lang, out arr) && !string.IsNullOrEmpty(arr[ix])) return arr[ix];
        Dictionary<string, string> w; string x;
        if (Strings.Win.TryGetValue(s, out w) && w.TryGetValue(Lang, out x)) return x;
        return s;
    }
    // Python-style "{}" placeholders, in order
    public static string F(string s, params object[] a) {
        string t = T(s); var sb = new StringBuilder(); int n = 0, i = 0;
        while (i < t.Length) {
            if (i + 1 < t.Length && t[i] == '{' && t[i + 1] == '}') { sb.Append(n < a.Length ? Convert.ToString(a[n]) : ""); n++; i += 2; }
            else sb.Append(t[i++]);
        }
        return sb.ToString();
    }
}

class KeyDef { public string Name; public ushort Vk; public ushort Sc; public bool Ext; public bool VkOnly; }

static class Keys2 {
    public static readonly List<KeyDef> All = new List<KeyDef>();
    public static readonly Dictionary<string, KeyDef> ByName = new Dictionary<string, KeyDef>();
    public static readonly Dictionary<int, KeyDef> ByScan = new Dictionary<int, KeyDef>();  // sc | (ext ? 0x100 : 0)
    static void A(string n, int vk, int sc, bool ext) {
        var k = new KeyDef { Name = "KEY_" + n, Vk = (ushort)vk, Sc = (ushort)sc, Ext = ext, VkOnly = sc == 0 };
        All.Add(k); ByName[k.Name] = k; if (sc != 0) ByScan[sc | (ext ? 0x100 : 0)] = k;
    }
    static Keys2() {
        string row1 = "QWERTYUIOP", row2 = "ASDFGHJKL", row3 = "ZXCVBNM";
        for (int i = 0; i < row1.Length; i++) A(row1[i].ToString(), row1[i], 0x10 + i, false);
        for (int i = 0; i < row2.Length; i++) A(row2[i].ToString(), row2[i], 0x1E + i, false);
        for (int i = 0; i < row3.Length; i++) A(row3[i].ToString(), row3[i], 0x2C + i, false);
        for (int i = 1; i <= 9; i++) A(i.ToString(), '0' + i, 0x01 + i, false);
        A("0", '0', 0x0B, false);
        A("ESC", 0x1B, 0x01, false); A("MINUS", 0xBD, 0x0C, false); A("EQUAL", 0xBB, 0x0D, false); A("BACKSPACE", 0x08, 0x0E, false);
        A("TAB", 0x09, 0x0F, false); A("LEFTBRACE", 0xDB, 0x1A, false); A("RIGHTBRACE", 0xDD, 0x1B, false); A("ENTER", 0x0D, 0x1C, false);
        A("LEFTCTRL", 0xA2, 0x1D, false); A("SEMICOLON", 0xBA, 0x27, false); A("APOSTROPHE", 0xDE, 0x28, false); A("GRAVE", 0xC0, 0x29, false);
        A("LEFTSHIFT", 0xA0, 0x2A, false); A("BACKSLASH", 0xDC, 0x2B, false); A("COMMA", 0xBC, 0x33, false); A("DOT", 0xBE, 0x34, false);
        A("SLASH", 0xBF, 0x35, false); A("RIGHTSHIFT", 0xA1, 0x36, false); A("KPASTERISK", 0x6A, 0x37, false); A("LEFTALT", 0xA4, 0x38, false);
        A("SPACE", 0x20, 0x39, false); A("CAPSLOCK", 0x14, 0x3A, false);
        for (int i = 1; i <= 10; i++) A("F" + i, 0x6F + i, 0x3A + i, false);
        A("NUMLOCK", 0x90, 0x45, true); A("SCROLLLOCK", 0x91, 0x46, false);
        A("KP7", 0x67, 0x47, false); A("KP8", 0x68, 0x48, false); A("KP9", 0x69, 0x49, false); A("KPMINUS", 0x6D, 0x4A, false);
        A("KP4", 0x64, 0x4B, false); A("KP5", 0x65, 0x4C, false); A("KP6", 0x66, 0x4D, false); A("KPPLUS", 0x6B, 0x4E, false);
        A("KP1", 0x61, 0x4F, false); A("KP2", 0x62, 0x50, false); A("KP3", 0x63, 0x51, false); A("KP0", 0x60, 0x52, false);
        A("KPDOT", 0x6E, 0x53, false); A("102ND", 0xE2, 0x56, false); A("F11", 0x7A, 0x57, false); A("F12", 0x7B, 0x58, false);
        int[] fsc = { 0x64, 0x65, 0x66, 0x67, 0x68, 0x69, 0x6A, 0x6B, 0x6C, 0x6D, 0x6E, 0x76 };
        for (int i = 0; i < 12; i++) A("F" + (13 + i), 0x7C + i, fsc[i], false);
        A("KPENTER", 0x0D, 0x1C, true); A("RIGHTCTRL", 0xA3, 0x1D, true); A("KPSLASH", 0x6F, 0x35, true); A("SYSRQ", 0x2C, 0x37, true);
        A("RIGHTALT", 0xA5, 0x38, true); A("HOME", 0x24, 0x47, true); A("UP", 0x26, 0x48, true); A("PAGEUP", 0x21, 0x49, true);
        A("LEFT", 0x25, 0x4B, true); A("RIGHT", 0x27, 0x4D, true); A("END", 0x23, 0x4F, true); A("DOWN", 0x28, 0x50, true);
        A("PAGEDOWN", 0x22, 0x51, true); A("INSERT", 0x2D, 0x52, true); A("DELETE", 0x2E, 0x53, true);
        A("LEFTMETA", 0x5B, 0x5B, true); A("RIGHTMETA", 0x5C, 0x5C, true); A("COMPOSE", 0x5D, 0x5D, true);
        A("PAUSE", 0x13, 0, false); A("PLAYPAUSE", 0xB3, 0, false); A("NEXTSONG", 0xB0, 0, false); A("PREVIOUSSONG", 0xB1, 0, false);
        A("STOPCD", 0xB2, 0, false); A("VOLUMEUP", 0xAF, 0, false); A("VOLUMEDOWN", 0xAE, 0, false); A("MUTE", 0xAD, 0, false);
    }
    public static readonly Dictionary<string, string> ModKey = new Dictionary<string, string> {
        {"C", "KEY_LEFTCTRL"}, {"Shift", "KEY_LEFTSHIFT"}, {"Alt", "KEY_LEFTALT"}, {"Super", "KEY_LEFTMETA"} };
    public static readonly HashSet<string> Modifiers = new HashSet<string> {
        "KEY_LEFTCTRL", "KEY_RIGHTCTRL", "KEY_LEFTSHIFT", "KEY_RIGHTSHIFT", "KEY_LEFTALT", "KEY_RIGHTALT", "KEY_LEFTMETA", "KEY_RIGHTMETA" };
    // "C-Shift-KEY_A" -> ["KEY_LEFTCTRL", "KEY_LEFTSHIFT", "KEY_A"]
    public static List<string> ComboKeys(string v) {
        var parts = v.Split('-'); var r = new List<string>();
        for (int i = 0; i < parts.Length - 1; i++) { string m; r.Add(ModKey.TryGetValue(parts[i], out m) ? m : parts[i]); }
        r.Add(parts[parts.Length - 1]); return r;
    }
}

static class Model {
    public const string Version = "1.1.7";
    public static readonly string Dir = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "Hypermouse");
    public static readonly string Store = Path.Combine(Dir, "profiles.json");
    public static readonly string Backups = Path.Combine(Dir, "backups");
    public static readonly string[] Sources = { "KEY_1", "KEY_2", "KEY_3", "KEY_4", "KEY_5", "KEY_6", "KEY_7", "KEY_8", "KEY_9", "KEY_0", "KEY_MINUS", "KEY_EQUAL" };
    // the extra buttons Windows can see (no BTN_FORWARD/BACK/TASK there)
    public static readonly string[][] Extra = {
        new[]{"XUpScroll", "Scroll up"}, new[]{"XDownScroll", "Scroll down"},
        new[]{"XLeftScroll", "Wheel tilt left"}, new[]{"XRightScroll", "Wheel tilt right"},
        new[]{"BTN_MIDDLE", "Middle button"}, new[]{"BTN_SIDE", "Back button"}, new[]{"BTN_EXTRA", "Forward button"} };
    public static readonly string[][] Actions = {
        new[]{"copy","Copy","C-KEY_C"}, new[]{"paste","Paste","C-KEY_V"}, new[]{"cut","Cut","C-KEY_X"},
        new[]{"undo","Undo","C-KEY_Z"}, new[]{"redo","Redo","C-Shift-KEY_Z"}, new[]{"selectall","Select all","C-KEY_A"},
        new[]{"back","Back (browser, files)","Alt-KEY_LEFT"}, new[]{"forward","Forward (browser, files)","Alt-KEY_RIGHT"},
        new[]{"newtab","New tab","C-KEY_T"}, new[]{"closetab","Close tab","C-KEY_W"}, new[]{"reopentab","Reopen closed tab","C-Shift-KEY_T"},
        new[]{"nexttab","Next tab","C-KEY_TAB"}, new[]{"prevtab","Previous tab","C-Shift-KEY_TAB"}, new[]{"refresh","Refresh","KEY_F5"},
        new[]{"zoomin","Zoom in","C-KEY_EQUAL"}, new[]{"zoomout","Zoom out","C-KEY_MINUS"},
        new[]{"playpause","Play / pause","KEY_PLAYPAUSE"}, new[]{"nextsong","Next track","KEY_NEXTSONG"},
        new[]{"prevsong","Previous track","KEY_PREVIOUSSONG"}, new[]{"volup","Volume up","KEY_VOLUMEUP"},
        new[]{"voldown","Volume down","KEY_VOLUMEDOWN"}, new[]{"mute","Mute","KEY_MUTE"},
        new[]{"screenshot","Screenshot","KEY_SYSRQ"}, new[]{"switchwin","Switch window","Alt-KEY_TAB"},
        new[]{"overview","Overview / app menu","KEY_LEFTMETA"}, new[]{"lock","Lock screen","Super-KEY_L"},
        new[]{"enter","Enter","KEY_ENTER"}, new[]{"escape","Escape","KEY_ESC"}, new[]{"delete","Delete key","KEY_DELETE"} };
    public static readonly string[][] Clicks = {
        new[]{"left","Left click","BTN_LEFT"}, new[]{"double","Double click","BTN_LEFT"},
        new[]{"right","Right click","BTN_RIGHT"}, new[]{"middle","Middle click","BTN_MIDDLE"} };
    public static bool Fixed(string src) { return Sources.Contains(src) || Extra.Any(e => e[0] == src); }
    public static string[] Action(string id) { foreach (var a in Actions) if (a[0] == id) return a; return null; }
    public static string[] Click(string id) { foreach (var c in Clicks) if (c[0] == id) return c; return null; }

    public static List<object> Profiles = new List<object>();
    public static Dictionary<string, object> Settings = new Dictionary<string, object>();
    static readonly Dictionary<string, object> Defaults = J.Obj("notify", true, "theme", "system", "turbo_rate", 10L,
        "macro_delay", 50L, "backups", true, "advanced", false, "language", "system", "stop_key", "C-Alt-KEY_END",
        "keypads", new List<object>(), "seen_keypads", new List<object>());

    public static object Setting(string k) { object v; return Settings.TryGetValue(k, out v) ? v : J.Get(Defaults, k); }
    public static bool SetB(string k) { return J.B(Setting(k), false); }
    public static long SetN(string k) { return J.N(Setting(k), 0); }
    public static string SetS(string k) { return J.S(Setting(k)); }

    public static void Load() {
        Profiles = new List<object>(); Settings = new Dictionary<string, object>();
        try {
            if (File.Exists(Store)) {
                var d = J.D(Json.Parse(File.ReadAllText(Store, Encoding.UTF8)));
                if (d != null) {
                    Profiles = J.L(J.Get(d, "profiles")) ?? new List<object>();
                    Settings = J.D(J.Get(d, "settings")) ?? new Dictionary<string, object>();
                }
            }
        } catch (Exception) {
            try { File.Copy(Store, Store + ".broken", true); } catch (Exception) { }
        }
        Profiles.RemoveAll(p => J.D(p) == null || string.IsNullOrEmpty(J.S(J.Get(J.D(p), "name"))));
        foreach (var o in Profiles) {
            var p = J.D(o);
            if (J.L(J.Get(p, "apps")) == null) p["apps"] = new List<object>();
            if (J.D(J.Get(p, "binds")) == null) p["binds"] = new Dictionary<string, object>();
        }
        Tr.Set(SetS("language"));
    }

    public static void Save() {
        Directory.CreateDirectory(Dir);
        string tmp = Store + ".tmp";
        File.WriteAllText(tmp, Json.Write(J.Obj("profiles", Profiles, "settings", Settings)), new UTF8Encoding(false));
        if (File.Exists(Store)) File.Replace(tmp, Store, null); else File.Move(tmp, Store);
        try { Backup(); } catch (Exception) { }
    }

    public static Dictionary<string, object> ExportData(List<object> profs) {
        return J.Obj("format", "hypermouse", "version", 1L, "profiles", profs);
    }

    static void Backup() {
        if (!SetB("backups")) return;
        Directory.CreateDirectory(Backups);
        var files = Directory.GetFiles(Backups, "*.hypermouse.json").OrderBy(f => f).ToList();
        string path;
        if (files.Count > 0 && (DateTime.Now - File.GetLastWriteTime(files.Last())).TotalMinutes < 10) path = files.Last();
        else path = Path.Combine(Backups, DateTime.Now.ToString("yyyy-MM-dd_HH-mm-ss") + ".hypermouse.json");
        File.WriteAllText(path, Json.Write(ExportData(Profiles)), new UTF8Encoding(false));
        files = Directory.GetFiles(Backups, "*.hypermouse.json").OrderBy(f => f).ToList();
        for (int i = 0; i < files.Count - 10; i++) File.Delete(files[i]);
    }

    public static string Name(object p) { return J.S(J.Get(J.D(p), "name")); }
    public static List<object> Apps(object p) { return J.L(J.Get(J.D(p), "apps")) ?? new List<object>(); }

    // program name matching: "game.exe" == "Game" == "GAME.EXE"
    public static string Norm(string app) {
        if (app == null) return "";
        app = app.Trim().ToLowerInvariant();
        return app.EndsWith(".exe") ? app.Substring(0, app.Length - 4) : app;
    }
    public static Dictionary<string, object> ProfileFor(string exe) {
        string n = Norm(exe);
        foreach (var o in Profiles) {
            var p = J.D(o);
            if (J.B(J.Get(p, "off"), false) || J.B(J.Get(p, "everywhere"), false)) continue;
            if (n.Length > 0 && Apps(p).Any(a => Norm(J.S(a)) == n)) return p;
        }
        foreach (var o in Profiles) {
            var p = J.D(o);
            if (!J.B(J.Get(p, "off"), false) && J.B(J.Get(p, "everywhere"), false)) return p;
        }
        return null;
    }

    // ---------- labels ----------
    public static string SourceLabel(string src) {
        int i = Array.IndexOf(Sources, src);
        if (i >= 0) return Tr.F("Button {}", i + 1);
        foreach (var e in Extra) if (e[0] == src) return Tr.T(e[1]);
        return Tr.F("Mouse key {}", ComboLabel(src));   // a key the mouse sends (budget mice)
    }
    public static string ComboLabel(string v) {
        if (string.IsNullOrEmpty(v)) return Tr.T("Choose");
        var parts = v.Split('-');
        var names = new Dictionary<string, string> { {"C", "Ctrl"}, {"Shift", "Shift"}, {"Alt", "Alt"}, {"Super", "Win"} };
        var outp = new List<string>();
        for (int i = 0; i < parts.Length - 1; i++) { string n; outp.Add(names.TryGetValue(parts[i], out n) ? n : parts[i]); }
        string key = parts[parts.Length - 1];
        if (key.StartsWith("KEY_")) key = key.Substring(4);
        if (key == "LEFTMETA" || key == "RIGHTMETA") key = "Win";
        else if (key.Length >= 3 && !(key[0] == 'F' && char.IsDigit(key[1])) && !key.StartsWith("KP")) key = key.Substring(0, 1) + key.Substring(1).ToLowerInvariant();
        outp.Add(key);
        return string.Join("+", outp);
    }
    public static string SimpleLabel(object v) {
        if (J.S(v) == "self") return Tr.T("Normal button");
        var d = J.D(v);
        if (d != null) {
            string t = J.S(J.Get(d, "type"));
            if (t == "action") { var a = Action(J.S(J.Get(d, "id"))); return a != null ? Tr.T(a[1]) : Tr.T("Action"); }
            if (t == "click") { var c = Click(J.S(J.Get(d, "click"))); return c != null ? Tr.T(c[1]) : Tr.T("Click"); }
        }
        return ComboLabel(J.S(v));
    }
    public static string Pretty(object v) {
        string t = J.Type(v);
        if (t == null) return Tr.T("Default");
        var d = J.D(v);
        switch (t) {
            case "key": return ComboLabel(J.S(v));
            case "action": case "click": return SimpleLabel(v);
            case "text": { string x = (J.S(J.Get(d, "text")) ?? "").Replace("\n", "⏎"); return Tr.F("Text: {}", x.Length <= 18 ? x : x.Substring(0, 17) + "…"); }
            case "disable": return Tr.T("Disabled");
            case "taphold": return Tr.F("Tap: {} · Hold: {}", SimpleLabel(J.Get(d, "tap")), SimpleLabel(J.Get(d, "hold")));
            case "toggle": return Tr.F("Hold down: {}", SimpleLabel(J.Get(d, "key")));
            case "nextprofile": return Tr.T("Next profile");
            case "macro": {
                var st = J.L(J.Get(d, "steps")) ?? new List<object>();
                string txt = string.Join(" → ", st.Take(4).Select(x => Pretty(x))) + (st.Count > 4 ? " …" : "");
                return Tr.F("Macro: {}", txt);
            }
            case "turbo": return Tr.F("Turbo: {} ({}/s)", Pretty(J.Get(d, "key")), J.N(J.Get(d, "rate"), 10));
            case "script": { string c = J.S(J.Get(d, "command")) ?? ""; return Tr.F("Script: {}", c.Length <= 22 ? c : c.Substring(0, 21) + "…"); }
        }
        return Tr.T("Default");
    }
}
