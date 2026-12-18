// Hypermouse for Windows – user interface (WinForms), tray icon and program entry.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;

static class Th {
    public static bool Dark;
    public static Color Bg, Side, Card, Btn, BtnHover, Fg, Dim, Accent, AccentFg, Hit, Danger, Line;
    public static Font Base, Bold, Small, Title;
    public static void Apply() {
        string t = Model.SetS("theme");
        if (t == "dark") Dark = true; else if (t == "light") Dark = false;
        else {
            Dark = false;
            try {
                var v = Registry.GetValue(@"HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize", "AppsUseLightTheme", 1);
                Dark = v is int && (int)v == 0;
            } catch (Exception) { }
        }
        if (Dark) {
            Bg = Color.FromArgb(36, 36, 40); Side = Color.FromArgb(46, 46, 51); Card = Color.FromArgb(54, 54, 59);
            Btn = Color.FromArgb(72, 72, 78); BtnHover = Color.FromArgb(88, 88, 95); Fg = Color.FromArgb(240, 240, 242);
            Dim = Color.FromArgb(160, 160, 168); Line = Color.FromArgb(44, 44, 48);
        } else {
            Bg = Color.FromArgb(250, 250, 251); Side = Color.FromArgb(235, 235, 238); Card = Color.White;
            Btn = Color.FromArgb(230, 230, 234); BtnHover = Color.FromArgb(215, 215, 221); Fg = Color.FromArgb(30, 30, 34);
            Dim = Color.FromArgb(105, 105, 112); Line = Color.FromArgb(232, 232, 236);
        }
        Accent = Color.FromArgb(53, 132, 228); AccentFg = Color.White; Hit = Color.FromArgb(Dark ? 90 : 60, 53, 132, 228);
        Danger = Color.FromArgb(224, 27, 36);
        Base = new Font("Segoe UI", 10f); Bold = new Font("Segoe UI Semibold", 10f); Small = new Font("Segoe UI", 8.75f);
        Title = new Font("Segoe UI Semibold", 11f);
    }
    public static void TitleBar(Form f) {
        int on = Dark ? 1 : 0;
        try { Native.DwmSetWindowAttribute(f.Handle, 20, ref on, 4); } catch (Exception) { }
    }
    public static Button Button(string text, bool accent) {
        var b = new Button { Text = text, FlatStyle = FlatStyle.Flat, AutoSize = true, AutoSizeMode = AutoSizeMode.GrowAndShrink,
            Font = Bold, BackColor = accent ? Accent : Btn, ForeColor = accent ? AccentFg : Fg, Padding = new Padding(8, 2, 8, 2),
            Cursor = Cursors.Hand, UseVisualStyleBackColor = false, Margin = new Padding(3) };
        b.FlatAppearance.BorderSize = 0;
        b.FlatAppearance.MouseOverBackColor = accent ? ControlPaint.Light(Accent, 0.2f) : BtnHover;
        return b;
    }
    public static void Style(Control c) {
        if (c is ComboBox) { var cb = (ComboBox)c; cb.FlatStyle = FlatStyle.Flat; cb.BackColor = Btn; cb.ForeColor = Fg; cb.Font = Base; }
        else if (c is TextBox) { c.BackColor = Btn; c.ForeColor = Fg; ((TextBox)c).BorderStyle = BorderStyle.FixedSingle; c.Font = Base; }
        else if (c is NumericUpDown) { c.BackColor = Btn; c.ForeColor = Fg; ((NumericUpDown)c).BorderStyle = BorderStyle.FixedSingle; c.Font = Base; }
        else if (c is ListBox) { c.BackColor = Card; c.ForeColor = Fg; ((ListBox)c).BorderStyle = BorderStyle.None; c.Font = Base; }
    }
}

// A small on/off switch.
class Toggle : Control {
    bool on;
    public event EventHandler Changed;
    public Toggle() { Size = new Size(44, 24); Cursor = Cursors.Hand; DoubleBuffered = true;
        SetStyle(ControlStyles.SupportsTransparentBackColor | ControlStyles.AllPaintingInWmPaint | ControlStyles.UserPaint, true); }
    public bool On { get { return on; } set { if (on != value) { on = value; Invalidate(); } } }
    protected override void OnClick(EventArgs e) { on = !on; Invalidate(); if (Changed != null) Changed(this, e); base.OnClick(e); }
    protected override void OnPaint(PaintEventArgs e) {
        var g = e.Graphics; g.SmoothingMode = SmoothingMode.AntiAlias;
        g.Clear(Parent != null ? Parent.BackColor : Th.Card);
        var r = new Rectangle(1, 1, Width - 3, Height - 3);
        using (var path = Round(r, r.Height / 2)) using (var b = new SolidBrush(on ? Th.Accent : Th.Btn)) g.FillPath(b, path);
        int d = Height - 7, x = on ? Width - d - 4 : 3;
        using (var b = new SolidBrush(Color.White)) g.FillEllipse(b, x, 3, d, d);
    }
    public static GraphicsPath Round(Rectangle r, int rad) {
        var p = new GraphicsPath(); int d = rad * 2;
        p.AddArc(r.X, r.Y, d, d, 180, 90); p.AddArc(r.Right - d, r.Y, d, d, 270, 90);
        p.AddArc(r.Right - d, r.Bottom - d, d, d, 0, 90); p.AddArc(r.X, r.Bottom - d, d, d, 90, 90); p.CloseFigure(); return p;
    }
}

// A card row: title (+ subtitle) on the left, controls on the right.
class Row : Panel {
    public Label TitleL, SubL; public FlowLayoutPanel Box;
    public Row(string title, string sub) {
        Height = string.IsNullOrEmpty(sub) ? 48 : 58; BackColor = Th.Card; Margin = new Padding(0, 0, 0, 1);
        Box = new FlowLayoutPanel { Dock = DockStyle.Right, AutoSize = true, AutoSizeMode = AutoSizeMode.GrowAndShrink,
            WrapContents = false, BackColor = Th.Card, Padding = new Padding(0, 0, 8, 0) };
        TitleL = new Label { Text = title, UseMnemonic = false, AutoSize = false, Font = Th.Base, ForeColor = Th.Fg, Location = new Point(14, string.IsNullOrEmpty(sub) ? 14 : 8),
            Height = 22, AutoEllipsis = true, BackColor = Color.Transparent };
        Controls.Add(Box); Controls.Add(TitleL);
        if (!string.IsNullOrEmpty(sub)) {
            SubL = new Label { Text = sub, UseMnemonic = false, AutoSize = false, Font = Th.Small, ForeColor = Th.Dim, Location = new Point(14, 30), Height = 20,
                AutoEllipsis = true, BackColor = Color.Transparent };
            Controls.Add(SubL);
        }
        Resize += (s, e) => Layout2();
        Box.SizeChanged += (s, e) => Layout2();
    }
    void Layout2() {
        int w = Math.Max(60, Width - Box.Width - 24);
        TitleL.Width = w; if (SubL != null) SubL.Width = w;
        foreach (Control c in Box.Controls) c.Margin = new Padding(3, Math.Max(0, (Height - c.Height) / 2), 3, 0);
    }
    public Row Add(Control c) { Box.Controls.Add(c); Layout2(); return this; }
}

class MainForm : Form {
    Panel sidebar, content, topbar;
    FlowLayoutPanel page;
    ComboBox profCombo;
    Label toast;
    System.Windows.Forms.Timer toastTimer = new System.Windows.Forms.Timer { Interval = 2200 };
    string tab = "buttons";
    bool shiftLayer;
    int profIndex;
    readonly Dictionary<string, Row> rows = new Dictionary<string, Row>();
    public NotifyIcon Tray;
    ToolStripMenuItem trayActive, trayOn, trayNotify, trayUpd;
    readonly List<string> seenKeypads = new List<string>();
    public const int HotkeyId = 0x484D;
    string newVer; bool checking, updating, updStarted;
    System.Windows.Forms.Timer updTimer = new System.Windows.Forms.Timer { Interval = 3 * 3600 * 1000 };

    public MainForm() {
        Text = "Hypermouse"; Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        StartPosition = FormStartPosition.CenterScreen; MinimumSize = new Size(760, 560);
        AutoScaleMode = AutoScaleMode.Dpi; Size = new Size(1000, 760);
        foreach (var o in J.L(Model.Setting("seen_keypads")) ?? new List<object>()) if (J.S(o) != null) seenKeypads.Add(J.S(o));
        BuildTray();
        BuildUi();
        toastTimer.Tick += (s, e) => { toast.Visible = false; toastTimer.Stop(); };
        updTimer.Tick += (s, e) => CheckUpdate(false); updTimer.Start();
        HandleCreated += (s, e) => { if (!updStarted) { updStarted = true; CheckUpdate(false); } };
        Engine.ButtonSeen = src => { try { BeginInvoke(new Action(() => Flash(src))); } catch (Exception) { } };
        Engine.ProfileChanged = (p, exe) => { try { BeginInvoke(new Action(() => OnActiveProfile(p, exe))); } catch (Exception) { } };
        Engine.NextProfileRequested = () => { try { BeginInvoke(new Action(NextProfile)); } catch (Exception) { } };
        Intercept.DeviceSeen = id => { try { BeginInvoke(new Action(() => KeypadSeen(id))); } catch (Exception) { } };
        Intercept.AutoEnabled = id => { try { BeginInvoke(new Action(() => {
            Model.Settings["keypads"] = Intercept.Enabled.Cast<object>().ToList(); SaveQuiet();
            ShowToast(Tr.F("Found mouse: {}", Intercept.Pretty(id))); if (tab != "buttons") Rebuild();
        })); } catch (Exception) { } };
        FormClosing += (s, e) => {
            if (e.CloseReason == CloseReason.UserClosing && !exiting) {
                e.Cancel = true; Hide();
                if (!Model.SetB("tray_told")) {
                    Model.Settings["tray_told"] = true; SaveQuiet();
                    Tray.ShowBalloonTip(3000, "Hypermouse", Tr.T("Hypermouse keeps running in the tray."), ToolTipIcon.Info);
                }
            }
        };
    }
    bool exiting;
    protected override void OnHandleCreated(EventArgs e) { base.OnHandleCreated(e); Th.TitleBar(this); RegisterStopKey(); }

    // ---------------- tray ----------------
    void BuildTray() {
        if (Tray != null) { Tray.Visible = false; Tray.Dispose(); }
        Tray = new NotifyIcon { Icon = Icon, Text = "Hypermouse", Visible = true };
        var m = new ContextMenuStrip();
        trayActive = new ToolStripMenuItem(Tr.T("No profile active")) { Enabled = false };
        trayOn = new ToolStripMenuItem(Tr.T("Mouse bindings on")) { Checked = Engine.Enabled };
        trayOn.Click += (s, e) => ToggleEnabled();
        trayNotify = new ToolStripMenuItem(Tr.T("Profile notices")) { Checked = Model.SetB("notify") };
        trayNotify.Click += (s, e) => { Model.Settings["notify"] = !Model.SetB("notify"); trayNotify.Checked = Model.SetB("notify"); SaveQuiet(); };
        trayUpd = new ToolStripMenuItem("") { Visible = false, ToolTipText = Tr.T("Downloads and installs the new version. Your profiles are kept.") };
        trayUpd.Click += (s, e) => { ShowMain(); DoUpdate(); };
        var open = new ToolStripMenuItem(Tr.T("Open Hypermouse")); open.Click += (s, e) => ShowMain();
        var quit = new ToolStripMenuItem(Tr.T("Exit")); quit.Click += (s, e) => { exiting = true; Tray.Visible = false; Engine.Shutdown(); Application.Exit(); };
        m.Items.AddRange(new ToolStripItem[] { trayActive, new ToolStripSeparator(), trayOn, trayNotify, new ToolStripSeparator(), trayUpd, open, quit });
        Tray.ContextMenuStrip = m;
        Tray.MouseClick += (s, e) => { if (e.Button == MouseButtons.Left) ShowMain(); };
        Tray.BalloonTipClicked += (s, e) => ShowMain();
        UpdateTray();
    }
    public void ShowMain() { Show(); if (WindowState == FormWindowState.Minimized) WindowState = FormWindowState.Normal; Activate(); }
    void UpdateTray() {
        var p = Engine.Active;
        trayUpd.Visible = newVer != null; trayUpd.Enabled = !updating;
        if (newVer != null) trayUpd.Text = Tr.F("Hypermouse {} is available", newVer) + " – " + Tr.T("Update");
        trayOn.Checked = Engine.Enabled;
        trayActive.Text = !Engine.Enabled ? Tr.T("Mouse bindings are OFF") : p == null ? Tr.T("No profile active") : Tr.F("Active: {}", Model.Name(p));
        Tray.Text = "Hypermouse – " + trayActive.Text;
        if (Tray.Text.Length > 63) Tray.Text = Tray.Text.Substring(0, 63);
    }
    Dictionary<string, object> lastShown;
    void OnActiveProfile(Dictionary<string, object> p, string exe) {
        UpdateTray();
        bool self = exe.Equals("Hypermouse.exe", StringComparison.OrdinalIgnoreCase);
        if (p == null && !self) lastShown = null;
        if (p == null || p == lastShown) return;   // (leaving for Hypermouse's own window and back: no new notice)
        lastShown = p;
        if (Engine.Enabled && Model.SetB("notify"))
            Tray.ShowBalloonTip(1800, Tr.F("{} profile active", Model.Name(p)), Tr.T("Your mouse bindings for this program are on."), ToolTipIcon.None);
    }
    public void ToggleEnabled() {
        Engine.Enabled = !Engine.Enabled;
        if (!Engine.Enabled) Engine.ReleaseAll();
        UpdateTray();
        if (Engine.Enabled) Tray.ShowBalloonTip(2000, Tr.T("Hypermouse ON"), Tr.T("Your mouse bindings are active again."), ToolTipIcon.Info);
        else Tray.ShowBalloonTip(2000, Tr.T("Hypermouse OFF"), Tr.T("All mouse bindings are off. Press the shortcut again to turn them on."), ToolTipIcon.Warning);
        if (tab == "settings") Rebuild();
    }
    void NextProfile() {
        string exe = Model.Norm(Engine.ActiveExe);
        var group = Model.Profiles.Select(J.D).Where(p => !J.B(J.Get(p, "everywhere"), false) && exe.Length > 0 &&
            Model.Apps(p).Any(a => Model.Norm(J.S(a)) == exe)).ToList();
        if (group.Count == 0) group = Model.Profiles.Select(J.D).Where(p => J.B(J.Get(p, "everywhere"), false)).ToList();
        if (group.Count < 2) { Tray.ShowBalloonTip(2000, "Hypermouse", Tr.T("There is only one profile for this program."), ToolTipIcon.None); return; }
        int cur = group.FindIndex(p => !J.B(J.Get(p, "off"), false));
        var nxt = group[(cur + 1) % group.Count];
        foreach (var p in group) { if (p == nxt) p.Remove("off"); else p["off"] = true; }
        SaveQuiet(); Engine.Reload(); UpdateTray(); Rebuild();
        Tray.ShowBalloonTip(1800, Tr.F("{} profile active", Model.Name(nxt)), Tr.T("Switched profile."), ToolTipIcon.None);
    }

    // ---------------- emergency stop hotkey ----------------
    public void RegisterStopKey() {
        Native.UnregisterHotKey(Handle, HotkeyId);
        string combo = Model.SetS("stop_key");
        if (string.IsNullOrEmpty(combo)) return;
        var parts = combo.Split('-'); uint mods = 0x4000;  // MOD_NOREPEAT
        for (int i = 0; i < parts.Length - 1; i++) {
            if (parts[i] == "C") mods |= 2; else if (parts[i] == "Alt") mods |= 1; else if (parts[i] == "Shift") mods |= 4; else if (parts[i] == "Super") mods |= 8;
        }
        KeyDef k;
        if (Keys2.ByName.TryGetValue(parts[parts.Length - 1], out k)) Native.RegisterHotKey(Handle, HotkeyId, mods, k.Vk);
    }
    protected override void WndProc(ref Message m) {
        if (m.Msg == 0x0312 && m.WParam.ToInt32() == HotkeyId) ToggleEnabled();
        base.WndProc(ref m);
    }

    // ---------------- layout ----------------
    void BuildUi() {
        SuspendLayout();
        Controls.Clear(); rows.Clear();
        BackColor = Th.Bg; ForeColor = Th.Fg; Font = Th.Base;
        sidebar = new Panel { Dock = DockStyle.Left, Width = 200, BackColor = Th.Side, Padding = new Padding(8, 12, 8, 8) };
        var head = new Label { Text = "Hypermouse", Font = Th.Title, ForeColor = Th.Fg, Dock = DockStyle.Top, Height = 40, TextAlign = ContentAlignment.MiddleLeft, Padding = new Padding(8, 0, 0, 0) };
        var nav = new FlowLayoutPanel { Dock = DockStyle.Fill, FlowDirection = FlowDirection.TopDown, WrapContents = false, BackColor = Th.Side };
        foreach (var t in new[] { new[] { "buttons", "🖱  " + Tr.T("Buttons") }, new[] { "programs", "▦  " + Tr.T("Programs") }, new[] { "settings", "⚙  " + Tr.T("Settings") } }) {
            string id = t[0];
            var b = new Button { Text = t[1], Width = 182, Height = 38, FlatStyle = FlatStyle.Flat, TextAlign = ContentAlignment.MiddleLeft,
                Font = Th.Base, ForeColor = Th.Fg, BackColor = tab == id ? Th.Btn : Th.Side, Cursor = Cursors.Hand, Margin = new Padding(0, 0, 0, 4),
                Padding = new Padding(8, 0, 0, 0) };
            b.FlatAppearance.BorderSize = 0; b.FlatAppearance.MouseOverBackColor = Th.BtnHover;
            b.Click += (s, e) => { tab = id; Rebuild(); };
            nav.Controls.Add(b);
        }
        var ver = new Label { Text = "v" + Model.Version, Dock = DockStyle.Bottom, Height = 24, ForeColor = Th.Dim, Font = Th.Small, Padding = new Padding(8, 0, 0, 0) };
        sidebar.Controls.Add(nav); sidebar.Controls.Add(ver); sidebar.Controls.Add(head);

        topbar = new Panel { Dock = DockStyle.Top, Height = 56, BackColor = Th.Bg, Padding = new Padding(14, 12, 14, 8) };
        var tf = new FlowLayoutPanel { Dock = DockStyle.Fill, WrapContents = false, BackColor = Th.Bg };
        tf.Controls.Add(new Label { Text = Tr.T("Profile"), AutoSize = true, ForeColor = Th.Dim, Margin = new Padding(0, 7, 6, 0) });
        profCombo = new ComboBox { DropDownStyle = ComboBoxStyle.DropDownList, Width = 360 }; Th.Style(profCombo);
        FillProfiles();
        profCombo.SelectedIndexChanged += (s, e) => { if (profCombo.SelectedIndex >= 0 && profCombo.SelectedIndex != profIndex) { profIndex = profCombo.SelectedIndex; shiftLayer = false; Rebuild(); } };
        tf.Controls.Add(profCombo);
        tf.Controls.Add(TopBtn("＋", Tr.T("New profile"), NewProfile));
        tf.Controls.Add(TopBtn("✎", Tr.T("Rename profile"), RenameProfile));
        tf.Controls.Add(TopBtn("🗑", Tr.T("Delete profile"), DeleteProfile));
        var menuB = TopBtn("☰", Tr.T("Save / load profiles"), null);
        var menu = new ContextMenuStrip();
        menu.Items.Add(Tr.T("Export this profile…"), null, (s, e) => Export(false));
        menu.Items.Add(Tr.T("Export all profiles…"), null, (s, e) => Export(true));
        menu.Items.Add(Tr.T("Import profiles…"), null, (s, e) => Import());
        menuB.Click += (s, e) => menu.Show(menuB, new Point(0, menuB.Height));
        tf.Controls.Add(menuB);
        topbar.Controls.Add(tf);

        content = new Panel { Dock = DockStyle.Fill, AutoScroll = true, BackColor = Th.Bg };
        page = new FlowLayoutPanel { FlowDirection = FlowDirection.TopDown, WrapContents = false, AutoSize = true,
            AutoSizeMode = AutoSizeMode.GrowAndShrink, BackColor = Th.Bg, Location = new Point(0, 0), Padding = new Padding(0, 8, 0, 30) };
        content.Controls.Add(page);
        content.Resize += (s, e) => Center();
        toast = new Label { AutoSize = true, Visible = false, BackColor = Color.FromArgb(40, 40, 44), ForeColor = Color.White,
            Padding = new Padding(14, 8, 14, 8), Font = Th.Base };
        Controls.Add(toast);
        Controls.Add(content); Controls.Add(topbar); Controls.Add(sidebar);
        toast.BringToFront();
        ResumeLayout();
        FillPage();
    }
    Button TopBtn(string txt, string tip, Action fn) {
        var b = Th.Button(txt, false); b.AutoSize = false; b.Size = new Size(36, 30); b.Padding = Padding.Empty; b.Font = Th.Base;
        new ToolTip().SetToolTip(b, tip);
        if (fn != null) b.Click += (s, e) => fn();
        return b;
    }
    public void Rebuild() {
        int scroll = content != null ? content.VerticalScroll.Value : 0;
        BuildUi();
        try { content.AutoScrollPosition = new Point(0, scroll); } catch (Exception) { }
    }
    int CW { get { return Math.Max(420, Math.Min(620, content.ClientSize.Width - 48)); } }
    void Center() {
        if (page == null) return;
        int cw = CW;
        foreach (Control c in page.Controls) c.Width = cw;
        page.Left = Math.Max(0, (content.ClientSize.Width - cw) / 2) + content.AutoScrollPosition.X;
    }
    void ShowToast(string msg) {
        toast.Text = msg; toast.Visible = true; toast.BringToFront();
        toast.Location = new Point(sidebar.Width + (ClientSize.Width - sidebar.Width - toast.Width) / 2, ClientSize.Height - toast.Height - 24);
        toastTimer.Stop(); toastTimer.Start();
    }
    void Persist(string msg) {
        try { Model.Save(); Engine.Reload(); UpdateTray(); ShowToast(msg ?? Tr.T("Saved")); }
        catch (Exception e) { ShowToast(Tr.F("Could not save: {}", e.Message)); }
    }
    void SaveQuiet() { try { Model.Save(); } catch (Exception) { } }

    Dictionary<string, object> Prof { get { return profIndex >= 0 && profIndex < Model.Profiles.Count ? J.D(Model.Profiles[profIndex]) : null; } }
    void FillProfiles() {
        profCombo.Items.Clear();
        foreach (var o in Model.Profiles) {
            var p = J.D(o); string n = Model.Name(p);
            if (J.B(J.Get(p, "off"), false)) n += "  (" + Tr.T("off") + ")";
            profCombo.Items.Add(n);
        }
        if (profIndex >= Model.Profiles.Count) profIndex = Model.Profiles.Count - 1;
        if (profIndex < 0 && Model.Profiles.Count > 0) profIndex = 0;
        if (profIndex >= 0) profCombo.SelectedIndex = profIndex;
    }

    // ---------------- page builders ----------------
    void Heading(string t) { page.Controls.Add(new Label { Text = t, Font = Th.Bold, ForeColor = Th.Fg, AutoSize = false, Height = 34, Padding = new Padding(2, 12, 0, 0) }); }
    void Desc(string t) {
        var l = new Label { Text = t, ForeColor = Th.Dim, AutoSize = false, Font = Th.Base, Padding = new Padding(2, 0, 0, 6) };
        l.Height = TextRenderer.MeasureText(t, Th.Base, new Size(CW - 10, 0), TextFormatFlags.WordBreak).Height + 10;
        page.Controls.Add(l);
    }
    void Gap() { page.Controls.Add(new Panel { Height = 10, BackColor = Th.Bg }); }
    Row AddRow(string title, string sub) { var r = new Row(title, sub); page.Controls.Add(r); return r; }
    Toggle Switch(bool on, Action<bool> fn) { var t = new Toggle { On = on }; t.Changed += (s, e) => fn(t.On); return t; }

    void FillPage() {
        page.SuspendLayout(); page.Controls.Clear();
        if (newVer != null) UpdateRow(Tr.F("Hypermouse {} is available", newVer), true);
        if (tab == "buttons") ButtonsPage(); else if (tab == "programs") ProgramsPage(); else SettingsPage();
        page.ResumeLayout(); Center();
    }

    bool Adv { get { return Model.SetB("advanced"); } }

    void ButtonsPage() {
        var p = Prof;
        if (p == null) { Desc(Tr.T("No profiles yet. Create one for your game or program.")); var b = Th.Button(Tr.T("New profile"), true); b.Click += (s, e) => NewProfile(); page.Controls.Add(b); return; }
        string hs = J.S(J.Get(p, "shift_btn"));
        if (!string.IsNullOrEmpty(hs) && Adv) {
            Heading(Tr.T("Layer"));
            var r = new FlowLayoutPanel { Height = 40, BackColor = Th.Bg, WrapContents = false };
            var bn = Th.Button(Tr.T("Normal"), !shiftLayer); var bs = Th.Button(Tr.F("Hypershift (hold {})", Model.SourceLabel(hs)), shiftLayer);
            bn.Click += (s, e) => { shiftLayer = false; Rebuild(); }; bs.Click += (s, e) => { shiftLayer = true; Rebuild(); };
            r.Controls.Add(bn); r.Controls.Add(bs); page.Controls.Add(r);
        } else shiftLayer = false;
        string layer = shiftLayer ? "binds_shift" : "binds";

        // first start: a short guide (new users only – someone with bindings already knows the app)
        bool anyBind = Model.Profiles.Any(o => (J.D(J.Get(J.D(o), "binds")) ?? new Dictionary<string, object>()).Values.Any(v => v != null));
        if (!J.B(Model.Setting("welcomed"), false) && !anyBind) {
            Heading(Tr.T("Welcome to Hypermouse"));
            Desc("1.  " + Tr.T("Press every button on your mouse once, and scroll – each one lights up and gets its own row.") + "\n" +
                 "2.  " + Tr.T("Click a button's binding to give it a new job: a key, a shortcut, a macro, turbo and more.") + "\n" +
                 "3.  " + Tr.T("Want different buttons per game? Make a profile and add the game under Programs."));
            var got = Th.Button(Tr.T("Got it"), true);
            tip.SetToolTip(got, Tr.T("Hides this guide. Your buttons stay as they are."));
            got.Click += (s, e) => { Model.Settings["welcomed"] = true; SaveQuiet(); Rebuild(); };
            page.Controls.Add(got);
            Gap();
        }

        var reset = Th.Button(Tr.T("Reset all"), false); reset.ForeColor = Th.Danger;
        reset.Click += (s, e) => {
            string q = shiftLayer ? Tr.F("Reset all bindings in {} (hypershift layer)?", Model.Name(p)) : Tr.F("Reset all bindings in {}?", Model.Name(p));
            if (MessageBox.Show(this, q + "\n\n" + Tr.T("Every button works as usual in this profile's programs again."), "Hypermouse", MessageBoxButtons.OKCancel, MessageBoxIcon.Question) == DialogResult.OK) {
                p[layer] = new Dictionary<string, object>(); Persist(Tr.T("All back to default")); Rebuild();
            }
        };

        bool side = Intercept.Status == "ok" || Model.Sources.Any(s => J.Get(J.D(J.Get(p, layer)), s) != null);
        Heading(Tr.T("Wheel and other buttons"));
        Desc(Tr.T("Press a mouse button and its row lights up. Click a binding to choose a key, ") + Tr.T("a macro, turbo or a script. ↺ = default.") +
             " " + Tr.T("Binding scroll up/down replaces normal scrolling in that program."));
        foreach (var e in Model.Extra) if (e[0] != hs) MakeRow(e[0], Tr.T(e[1]), layer);
        Gap();
        Heading(Tr.T("Side buttons 1–12 (MMO mice)"));
        if (Intercept.Status != "ok") Desc(Tr.T("Side buttons 1–12 (MMO mice) need the free Interception driver on Windows.") + " " + Tr.T("See Settings → Mice."));
        else if (Intercept.Enabled.Count == 0) Desc(Tr.T("Switch on your mouse's side keypad under Settings → Mice."));
        if (side) for (int i = 0; i < 12; i++) if (Model.Sources[i] != hs) MakeRow(Model.Sources[i], Tr.F("Button {}", i + 1), layer);
        var others = OtherKeys(p);
        if (others.Count > 0) {
            Gap();
            Heading(Tr.T("Other buttons on your mouse"));
            Desc(Tr.T("Buttons your mouse sends as keys (common on budget mice). Press one and it shows up here."));
            foreach (var k in others) if (k != hs) MakeRow(k, Model.SourceLabel(k), layer);
        }
        Gap();
        var rr = new FlowLayoutPanel { Height = 40, BackColor = Th.Bg }; rr.Controls.Add(reset); page.Controls.Add(rr);
    }

    void MakeRow(string src, string title, string layer) {
        var p = Prof;
        var binds = J.D(J.Get(p, layer));
        object v = J.Get(binds, src);
        var r = AddRow(title, null);
        var b = Th.Button(Model.Pretty(v), false);
        if (v == null) b.ForeColor = Th.Dim;
        b.MaximumSize = new Size(360, 0); b.AutoEllipsis = true;
        b.Click += (s, e) => {
            bool wheel = src.StartsWith("X");
            using (var d = new BindDialog(title, v, !wheel && layer == "binds")) {
                if (d.ShowDialog(this) == DialogResult.OK) {
                    if (J.D(J.Get(p, layer)) == null) p[layer] = new Dictionary<string, object>();
                    var bd = J.D(J.Get(p, layer));
                    if (d.Result == null) bd.Remove(src); else bd[src] = d.Result;
                    Persist(null); Rebuild();
                }
            }
        };
        var reset = TopBtn("↺", Tr.T("Back to default"), () => { var bd = J.D(J.Get(p, layer)); if (bd != null) bd.Remove(src); Persist(null); Rebuild(); });
        reset.Visible = v != null;
        r.Add(b); r.Add(reset);
        rows[src] = r;
    }

    List<string> SeenKeys() { return (J.L(Model.Setting("seen_keys")) ?? new List<object>()).Select(J.S).Where(x => x != null).ToList(); }
    List<string> OtherKeys(Dictionary<string, object> p) {
        var l = SeenKeys();
        foreach (var lay in new[] { "binds", "binds_shift" }) { var b = J.D(J.Get(p, lay)); if (b != null) foreach (var k in b.Keys) if (!Model.Fixed(k) && !l.Contains(k)) l.Add(k); }
        return l;
    }
    readonly Dictionary<Row, System.Windows.Forms.Timer> fades = new Dictionary<Row, System.Windows.Forms.Timer>();
    readonly ToolTip tip = new ToolTip();
    void Flash(string src) {
        if (!Model.Fixed(src) && !SeenKeys().Contains(src)) {   // a new button the mouse sends as a key
            var l = SeenKeys(); l.Add(src); Model.Settings["seen_keys"] = l.Cast<object>().ToList(); SaveQuiet();
            ShowToast(Tr.F("New button: {}", Model.SourceLabel(src)));
            if (tab == "buttons") Rebuild();
        }
        Row r;
        if (tab != "buttons" || !rows.TryGetValue(src, out r)) return;
        // light up at once, stay lit a moment, then fade back smoothly (same feel as on Linux)
        var hi = Th.Dark ? Color.FromArgb(48, 75, 110) : Color.FromArgb(205, 225, 250);
        System.Windows.Forms.Timer old;
        if (fades.TryGetValue(r, out old)) { old.Stop(); old.Dispose(); fades.Remove(r); }
        r.BackColor = hi; r.Box.BackColor = hi;
        var start = DateTime.UtcNow;
        var t = new System.Windows.Forms.Timer { Interval = 30 };
        fades[r] = t;
        t.Tick += (s, e) => {
            double ms = (DateTime.UtcNow - start).TotalMilliseconds - 350;
            if (r.IsDisposed) { t.Stop(); t.Dispose(); fades.Remove(r); return; }
            if (ms < 0) return;
            double k = Math.Min(1.0, ms / 650.0); k = 1 - (1 - k) * (1 - k);   // ease out
            var c = Color.FromArgb((int)(hi.R + (Th.Card.R - hi.R) * k), (int)(hi.G + (Th.Card.G - hi.G) * k), (int)(hi.B + (Th.Card.B - hi.B) * k));
            r.BackColor = c; r.Box.BackColor = c;
            if (k >= 1) { t.Stop(); t.Dispose(); fades.Remove(r); }
        };
        t.Start();
        try { content.ScrollControlIntoView(r); } catch (Exception) { }
    }

    void ProgramsPage() {
        var p = Prof;
        if (p == null) { ButtonsPage(); return; }
        AddRow(Tr.T("Profile on"), Tr.T("Turn it off to keep the profile without using it"))
            .Add(Switch(!J.B(J.Get(p, "off"), false), on => { if (on) p.Remove("off"); else p["off"] = true; Persist(on ? null : Tr.T("Profile off")); FillProfiles(); }));
        bool every = J.B(J.Get(p, "everywhere"), false);
        AddRow(Tr.T("All programs"), Tr.T("Use this profile everywhere (program profiles still win in their programs)"))
            .Add(Switch(every, on => { if (on) p["everywhere"] = true; else p.Remove("everywhere"); Persist(on ? Tr.T("Applies to all programs") : Tr.T("Applies to chosen programs")); Rebuild(); }));
        if (!every) {
            Heading(Tr.T("Applies to"));
            Desc(Tr.T("This profile's bindings only work in these programs. ") + Tr.T("Everywhere else the buttons work as usual."));
            var apps = Model.Apps(p);
            if (apps.Count == 0) AddRow(Tr.T("No programs yet"), Tr.T("Add one with + – otherwise the profile is not used"));
            foreach (var a in apps.ToList()) {
                string name = J.S(a);
                AddRow(name, null).Add(TopBtn("−", Tr.T("Remove program"), () => { apps.Remove(a); Persist(Tr.T("Program removed")); Rebuild(); }));
            }
            var add = Th.Button("＋  " + Tr.T("Add program"), true);
            add.Click += (s, e) => AddProgram();
            var fl = new FlowLayoutPanel { Height = 44, BackColor = Th.Bg, Padding = new Padding(0, 6, 0, 0) }; fl.Controls.Add(add); page.Controls.Add(fl);
        }
        if (Adv) {
            Heading(Tr.T("Hypershift"));
            var cb = new ComboBox { DropDownStyle = ComboBoxStyle.DropDownList, Width = 220 }; Th.Style(cb);
            var srcs = new List<string> { null }; cb.Items.Add(Tr.T("Off"));
            foreach (var e in Model.Extra) if (!e[0].StartsWith("X")) { srcs.Add(e[0]); cb.Items.Add(Tr.T(e[1])); }
            if (Intercept.Status == "ok") for (int i = 0; i < 12; i++) { srcs.Add(Model.Sources[i]); cb.Items.Add(Tr.F("Button {}", i + 1)); }
            foreach (var k in OtherKeys(p)) { srcs.Add(k); cb.Items.Add(Model.SourceLabel(k)); }
            int sel = srcs.IndexOf(J.S(J.Get(p, "shift_btn"))); cb.SelectedIndex = Math.Max(0, sel);
            cb.SelectedIndexChanged += (s, e) => {
                string v = srcs[cb.SelectedIndex];
                if (v == null) { p.Remove("shift_btn"); Persist(Tr.F("Hypershift: {}", Tr.T("off"))); }
                else { p["shift_btn"] = v; var bd = J.D(J.Get(p, "binds")); if (bd != null) bd.Remove(v); Persist(Tr.F("Hypershift: {}", Model.SourceLabel(v))); }
            };
            AddRow(Tr.T("Hypershift button"), Tr.T("Hold it to give every other button a second binding")).Add(cb);
        }
    }

    void SettingsPage() {
        Heading(Tr.T("Appearance"));
        var themes = new[] { "system", "light", "dark" };
        var tc = new ComboBox { DropDownStyle = ComboBoxStyle.DropDownList, Width = 180 }; Th.Style(tc);
        tc.Items.AddRange(new object[] { Tr.T("Follow system"), Tr.T("Light"), Tr.T("Dark") });
        tc.SelectedIndex = Math.Max(0, Array.IndexOf(themes, Model.SetS("theme")));
        tc.SelectedIndexChanged += (s, e) => { Model.Settings["theme"] = themes[tc.SelectedIndex]; SaveQuiet(); Th.Apply(); Th.TitleBar(this); Rebuild(); };
        AddRow(Tr.T("Theme"), null).Add(tc);
        var langs = new List<string> { "system" }; var lc = new ComboBox { DropDownStyle = ComboBoxStyle.DropDownList, Width = 180 }; Th.Style(lc);
        lc.Items.Add(Tr.T("Follow system"));
        foreach (var n in Strings.Names) { langs.Add(n[0]); lc.Items.Add(n[1]); }
        lc.SelectedIndex = Math.Max(0, langs.IndexOf(Model.SetS("language") ?? "system"));
        lc.SelectedIndexChanged += (s, e) => { Model.Settings["language"] = langs[lc.SelectedIndex]; SaveQuiet(); Tr.Set(langs[lc.SelectedIndex]); BuildTray(); Rebuild(); };
        AddRow(Tr.T("Language"), null).Add(lc);

        Heading(Tr.T("General"));
        AddRow(Tr.T("Mouse bindings on"), Tr.T("Turns all mouse bindings off and on")).Add(Switch(Engine.Enabled, on => { if (on != Engine.Enabled) ToggleEnabled(); }));
        AddRow(Tr.T("Notice when a profile becomes active"), null).Add(Switch(Model.SetB("notify"), on => { Model.Settings["notify"] = on; trayNotify.Checked = on; SaveQuiet(); }));
        AddRow(Tr.T("Start at login"), Tr.T("Turn mouse bindings on automatically when you log in")).Add(Switch(Autostart, on => { Autostart = on; }));
        var sk = Th.Button(Model.ComboLabel(Model.SetS("stop_key")), false);
        sk.Click += (s, e) => {
            using (var d = new KeyCaptureForm(Tr.T("Press the new key combination (with Ctrl, Alt or Super). Esc cancels."), true)) {
                if (d.ShowDialog(this) == DialogResult.OK && d.Combo != null) { Model.Settings["stop_key"] = d.Combo; SaveQuiet(); RegisterStopKey(); ShowToast(Tr.F("Emergency stop: {}", Model.ComboLabel(d.Combo))); Rebuild(); }
            }
        };
        AddRow(Tr.T("Emergency stop shortcut"), Tr.T("Turns all mouse bindings off and on")).Add(sk);
        UpdateRow(Tr.F("Version {}", Model.Version), false);

        Heading(Tr.T("Mice"));
        if (Intercept.Status == "ok") {
            Desc(Tr.T("Normal mouse buttons work on every mouse. For side buttons 1–12, switch on your mouse's side keypad here. Press a side button to make it show up."));
            if (seenKeypads.Count == 0) AddRow(Tr.T("Press a button on your mouse (or scroll) and it shows up here."), null);
            foreach (var id in seenKeypads.ToList()) {
                string idc = id;
                AddRow(Intercept.Pretty(id), id).Add(Switch(Intercept.Enabled.Contains(id), on => {
                    if (on) { Intercept.Enabled.Add(idc); Intercept.Disabled.Remove(idc); } else { Intercept.Enabled.Remove(idc); Intercept.Disabled.Add(idc); }
                    Model.Settings["keypads"] = Intercept.Enabled.Cast<object>().ToList();
                    Model.Settings["keypads_off"] = Intercept.Disabled.Cast<object>().ToList(); Persist(Tr.T("Mice updated"));
                }));
            }
        } else {
            Desc(Tr.T("Normal mouse buttons, the wheel and back/forward work on every mouse without anything extra.") + " " +
                 Tr.T("Side buttons 1–12 (MMO mice) need the free Interception driver on Windows.") + " " +
                 Tr.T("Hypermouse can install it for you (needs administrator rights and a restart)."));
            var l = Th.Button(Tr.T("Install…"), true);
            l.Click += (s, e) => InstallInterception(l);
            AddRow("Interception", Intercept.Status == "nodriver" ? Tr.T("Restart Windows to finish the installation") : Tr.T("Not installed")).Add(l);
        }

        Heading(Tr.T("Advanced"));
        AddRow(Tr.T("Advanced features"), Tr.T("Hypershift, tap/hold, macros, turbo, scripts and more")).Add(Switch(Adv, on => { Model.Settings["advanced"] = on; SaveQuiet(); Rebuild(); }));
        if (Adv) {
            Heading(Tr.T("Defaults for new bindings"));
            foreach (var t in new[] { new object[] { "turbo_rate", Tr.T("Turbo presses per second"), 1, 30, 1 }, new object[] { "macro_delay", Tr.T("Macro pause between keys (ms)"), 0, 2000, 10 } }) {
                string key = (string)t[0];
                var nu = new NumericUpDown { Minimum = (int)t[2], Maximum = (int)t[3], Increment = (int)t[4], Width = 90, Value = Math.Max((int)t[2], Math.Min((int)t[3], Model.SetN(key))) };
                Th.Style(nu);
                nu.ValueChanged += (s, e) => { Model.Settings[key] = (long)nu.Value; SaveQuiet(); };
                AddRow((string)t[1], null).Add(nu);
            }
            Heading(Tr.T("Backups"));
            var ob = TopBtn("📂", Tr.T("Open backup folder"), () => { Directory.CreateDirectory(Model.Backups); Process.Start("explorer.exe", "\"" + Model.Backups + "\""); });
            AddRow(Tr.T("Automatic backups"), Tr.T("Keeps the last 10 versions of your profiles. Restore with Import in the ☰ menu."))
                .Add(Switch(Model.SetB("backups"), on => { Model.Settings["backups"] = on; SaveQuiet(); })).Add(ob);
        }
    }

    // ---------------- updates ----------------
    // banner=true: the "new version" bar at the top of every page; false: the Version row in Settings
    void UpdateRow(string title, bool banner) {
        string sub = banner ? Tr.T(updating ? "Hypermouse restarts by itself when it is done." : "Downloads and installs the new version. Your profiles are kept.")
            : checking ? Tr.T("Checking…") : newVer != null ? Tr.F("Hypermouse {} is available", newVer) : Tr.T("Up to date");
        var r = AddRow(title, sub);
        if (banner || newVer != null) {
            var u = Th.Button(updating ? Tr.T("Downloading…") : Tr.T("Update"), true); u.Enabled = !updating;
            new ToolTip().SetToolTip(u, Tr.T("Downloads and installs the new version. Your profiles are kept."));
            u.Click += (s, e) => DoUpdate();
            r.Add(u);
        }
        if (!banner) {
            var c = Th.Button(Tr.T("Check for updates"), false); c.Enabled = !checking && !updating;
            new ToolTip().SetToolTip(c, Tr.T("Asks GitHub right now if there is a newer Hypermouse"));
            c.Click += (s, e) => CheckUpdate(true);
            r.Add(c);
        }
    }
    void CheckUpdate(bool force) {
        if (checking) return;
        checking = force; if (force) Rebuild();
        new Thread(() => {
            string v = Updater.Newer(force);
            try { BeginInvoke(new Action(() => {
                bool told = v != null && Model.SetS("update_told") == v;
                checking = false; bool changed = v != newVer; newVer = v;
                if (changed || force) Rebuild();
                UpdateTray();
                if (v != null && !told && !Visible) {
                    Model.Settings["update_told"] = v; SaveQuiet();
                    Tray.ShowBalloonTip(4000, Tr.F("Hypermouse {} is available", v), Tr.T("Downloads and installs the new version. Your profiles are kept."), ToolTipIcon.Info);
                }
            })); } catch (Exception) { }
        }) { IsBackground = true }.Start();
    }
    void DoUpdate() {
        if (updating || newVer == null) return;
        updating = true; Rebuild();
        string ver = newVer;
        new Thread(() => {
            string err = null;
            try { Updater.Install(ver); } catch (Exception ex) { err = ex.Message; }
            try { BeginInvoke(new Action(() => {
                if (err == null) { exiting = true; Tray.Visible = false; Engine.Shutdown(); Application.Exit(); return; }
                updating = false; Rebuild();
                MessageBox.Show(this, Tr.T("Update failed") + ": " + err + "\n\n" + Tr.T("Nothing was changed. The download page opens so you can get the new version by hand."),
                    "Hypermouse", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                try { Process.Start("https://github.com/" + Updater.Repo + "/releases/latest"); } catch (Exception) { }
            })); } catch (Exception) { }
        }) { IsBackground = true }.Start();
    }

    // ---------------- side-button driver (Interception, by Francisco Lopes, LGPL-3.0 for non-commercial use) ----------------
    void InstallInterception(Button b) {
        if (MessageBox.Show(this, Tr.T("Hypermouse will download the free Interception driver from its official page (github.com/oblitum/Interception) and install it. Windows asks for administrator rights. Restart Windows afterwards.") +
            "\n\n" + Tr.T("Continue?"), "Hypermouse", MessageBoxButtons.OKCancel, MessageBoxIcon.Information) != DialogResult.OK) return;
        b.Enabled = false; b.Text = Tr.T("Downloading…");
        var t = new Thread(() => {
            string err = null;
            try {
                System.Net.ServicePointManager.SecurityProtocol = (System.Net.SecurityProtocolType)3072;   // TLS 1.2
                string dir = Path.Combine(Model.Dir, "interception");
                if (Directory.Exists(dir)) Directory.Delete(dir, true);
                Directory.CreateDirectory(dir);
                string zip = Path.Combine(dir, "Interception.zip");
                using (var wc = new System.Net.WebClient()) wc.DownloadFile("https://github.com/oblitum/Interception/releases/download/v1.0.1/Interception.zip", zip);
                System.IO.Compression.ZipFile.ExtractToDirectory(zip, dir);
                string root = Path.Combine(dir, "Interception");
                File.Copy(Path.Combine(root, "library", "x64", "interception.dll"), Path.Combine(Model.Dir, "interception.dll"), true);
                var psi = new ProcessStartInfo(Path.Combine(root, "command line installer", "install-interception.exe"), "/install") { Verb = "runas", UseShellExecute = true, WindowStyle = ProcessWindowStyle.Hidden };
                var pr = Process.Start(psi); pr.WaitForExit();
                if (pr.ExitCode != 0) err = "exit " + pr.ExitCode;
            } catch (Exception ex) { err = ex.Message; }
            BeginInvoke(new Action(() => {
                if (err != null) { b.Enabled = true; b.Text = Tr.T("Install…"); ShowToast(Tr.F("Could not install: {}", err)); return; }
                Intercept.Status = "nodriver"; Rebuild();
                if (MessageBox.Show(this, Tr.T("Done. Restart Windows now to switch on the side buttons?"), "Hypermouse", MessageBoxButtons.YesNo, MessageBoxIcon.Question) == DialogResult.Yes)
                    Process.Start(new ProcessStartInfo("shutdown.exe", "/r /t 5") { UseShellExecute = false, CreateNoWindow = true });
            }));
        }) { IsBackground = true };
        t.Start();
    }

    // ---------------- start at login ----------------
    const string RunKey = @"Software\Microsoft\Windows\CurrentVersion\Run";
    public static bool Autostart {
        get { using (var k = Registry.CurrentUser.OpenSubKey(RunKey)) return k != null && k.GetValue("Hypermouse") != null; }
        set {
            using (var k = Registry.CurrentUser.CreateSubKey(RunKey)) {
                if (value) k.SetValue("Hypermouse", "\"" + Application.ExecutablePath + "\" --tray"); else k.DeleteValue("Hypermouse", false);
            }
        }
    }

    void KeypadSeen(string id) {
        if (seenKeypads.Contains(id)) return;
        seenKeypads.Add(id);
        Model.Settings["seen_keypads"] = seenKeypads.Cast<object>().ToList(); SaveQuiet();
        if (tab == "settings") Rebuild();
    }

    // ---------------- profiles ----------------
    void NewProfile() {
        string name = InputBox.Ask(this, Tr.T("New profile"), Tr.T("What is the game or program called?"), "", Tr.T("Create"));
        if (string.IsNullOrWhiteSpace(name)) return;
        name = name.Trim();
        if (Model.Profiles.Any(o => string.Equals(Model.Name(o), name, StringComparison.OrdinalIgnoreCase))) { ShowToast(Tr.T("A profile with that name already exists")); return; }
        Model.Profiles.Add(J.Obj("name", name, "apps", new List<object>(), "binds", new Dictionary<string, object>()));
        profIndex = Model.Profiles.Count - 1; tab = "programs";
        Persist(Tr.T("Profile created – choose its programs under Programs")); Rebuild();
    }
    void RenameProfile() {
        var p = Prof; if (p == null) return;
        string name = InputBox.Ask(this, Tr.T("Rename profile"), Tr.T("New name for the profile:"), Model.Name(p), Tr.T("Rename"));
        if (string.IsNullOrWhiteSpace(name)) return;
        name = name.Trim();
        if (Model.Profiles.Any(o => o != p && string.Equals(Model.Name(o), name, StringComparison.OrdinalIgnoreCase))) { ShowToast(Tr.T("A profile with that name already exists")); return; }
        p["name"] = name; Persist(Tr.T("Renamed")); Rebuild();
    }
    void DeleteProfile() {
        var p = Prof; if (p == null) return;
        if (MessageBox.Show(this, Tr.F("Delete profile {}?", Model.Name(p)) + "\n\n" + Tr.T("Its bindings are removed. The buttons work as usual in those programs."),
            "Hypermouse", MessageBoxButtons.OKCancel, MessageBoxIcon.Warning) != DialogResult.OK) return;
        Model.Profiles.Remove(p); profIndex = Math.Max(0, profIndex - 1);
        Persist(Tr.T("Profile deleted")); Rebuild();
    }
    void AddProgram() {
        var p = Prof; if (p == null) return;
        using (var d = new AddProgramForm()) {
            if (d.ShowDialog(this) != DialogResult.OK) return;
            var apps = Model.Apps(p); if (J.L(J.Get(p, "apps")) == null) p["apps"] = apps;
            int n = 0;
            foreach (var a in d.Chosen) if (!apps.Any(x => Model.Norm(J.S(x)) == Model.Norm(a))) { apps.Add(a); n++; }
            if (n > 0) { Persist(d.Chosen.Count == 1 ? Tr.F("Added: {}", d.Chosen[0]) : Tr.T("Program added")); Rebuild(); }
        }
    }
    void Export(bool all) {
        var profs = all ? Model.Profiles : (Prof != null ? new List<object> { Prof } : new List<object>());
        string name = all ? "hypermouse" : (Prof != null ? string.Join("-", Model.Name(Prof).Split(Path.GetInvalidFileNameChars())) : "hypermouse");
        using (var d = new SaveFileDialog { Title = Tr.T("Export profiles"), FileName = name + ".hypermouse.json", Filter = "Hypermouse (*.json)|*.json" }) {
            if (d.ShowDialog(this) != DialogResult.OK) return;
            try { File.WriteAllText(d.FileName, Json.Write(Model.ExportData(profs)), new System.Text.UTF8Encoding(false)); ShowToast(Tr.F("Exported {} profile(s)", profs.Count)); }
            catch (Exception e) { ShowToast(Tr.F("Could not export: {}", e.Message)); }
        }
    }
    void Import() {
        using (var d = new OpenFileDialog { Title = Tr.T("Import profiles"), Filter = "Hypermouse (*.json)|*.json|*.*|*.*" }) {
            if (d.ShowDialog(this) != DialogResult.OK) return;
            try {
                var data = J.D(Json.Parse(File.ReadAllText(d.FileName)));
                string fmt = J.S(J.Get(data, "format"));
                var list = (J.L(J.Get(data, "profiles")) ?? new List<object>()).Select(J.D).Where(x => x != null && !string.IsNullOrEmpty(Model.Name(x))).ToList();
                if ((fmt != "hypermouse" && fmt != "mouse-bindings") || list.Count == 0) throw new Exception("not a Hypermouse file");
                var names = new HashSet<string>(Model.Profiles.Select(o => Model.Name(o).ToLowerInvariant()));
                foreach (var np in list) {
                    string b = Model.Name(np); int n = 2;
                    while (names.Contains(Model.Name(np).ToLowerInvariant())) np["name"] = b + " (" + (n++) + ")";
                    names.Add(Model.Name(np).ToLowerInvariant());
                    if (J.L(J.Get(np, "apps")) == null) np["apps"] = new List<object>();
                    if (J.D(J.Get(np, "binds")) == null) np["binds"] = new Dictionary<string, object>();
                    Model.Profiles.Add(np);
                }
                profIndex = Model.Profiles.Count - 1;
                Persist(Tr.F("Imported {} profile(s)", list.Count)); Rebuild();
            } catch (Exception e) { ShowToast(Tr.F("Could not import: {}", e.Message)); }
        }
    }
}

static class InputBox {
    public static string Ask(IWin32Window owner, string title, string text, string initial, string ok) {
        using (var f = new Form { Text = title, FormBorderStyle = FormBorderStyle.FixedDialog, MaximizeBox = false, MinimizeBox = false,
            StartPosition = FormStartPosition.CenterParent, ClientSize = new Size(420, 140), BackColor = Th.Bg, ForeColor = Th.Fg, Font = Th.Base, ShowInTaskbar = false }) {
            var l = new Label { Text = text, Location = new Point(16, 14), AutoSize = true };
            var tb = new TextBox { Text = initial, Location = new Point(16, 44), Width = 388 }; Th.Style(tb);
            var okb = Th.Button(ok, true); okb.DialogResult = DialogResult.OK;
            var cb = Th.Button(Tr.T("Cancel"), false); cb.DialogResult = DialogResult.Cancel;
            var fl = new FlowLayoutPanel { FlowDirection = FlowDirection.RightToLeft, Dock = DockStyle.Bottom, Height = 48, Padding = new Padding(8) };
            fl.Controls.Add(okb); fl.Controls.Add(cb);
            f.Controls.Add(l); f.Controls.Add(tb); f.Controls.Add(fl);
            f.AcceptButton = okb; f.CancelButton = cb;
            f.HandleCreated += (s, e) => Th.TitleBar(f);
            return f.ShowDialog(owner) == DialogResult.OK ? tb.Text : null;
        }
    }
}

// Captures one key combination (scan codes, so it is the same physical key on every layout).
class KeyCaptureForm : Form {
    public string Combo; bool needMod; string pendingMod;
    public KeyCaptureForm(string text, bool needModifier) {
        needMod = needModifier;
        Text = "Hypermouse"; FormBorderStyle = FormBorderStyle.FixedDialog; MaximizeBox = MinimizeBox = false; ShowInTaskbar = false;
        StartPosition = FormStartPosition.CenterParent; ClientSize = new Size(400, 110); BackColor = Th.Bg; ForeColor = Th.Fg; Font = Th.Base; KeyPreview = true;
        Controls.Add(new Label { Text = text, Dock = DockStyle.Fill, TextAlign = ContentAlignment.MiddleCenter });
        HandleCreated += (s, e) => Th.TitleBar(this);
    }
    protected override bool ProcessCmdKey(ref Message msg, Keys keyData) {
        if (msg.Msg == 0x100 || msg.Msg == 0x104) {
            string name = KeyCapture.Name(msg.LParam);
            if (name == "KEY_ESC" && KeyCapture.Mods().Count == 0) { DialogResult = DialogResult.Cancel; return true; }
            if (name == null) return true;
            if (Keys2.Modifiers.Contains(name)) { pendingMod = name; return true; }
            var mods = KeyCapture.Mods();
            if (needMod && mods.Count == 0) return true;
            Combo = KeyCapture.Join(mods, name); DialogResult = DialogResult.OK; return true;
        }
        return base.ProcessCmdKey(ref msg, keyData);
    }
}

static class KeyCapture {
    public static string Name(IntPtr lParam) {
        long l = lParam.ToInt64();
        int sc = (int)((l >> 16) & 0xFF); bool ext = ((l >> 24) & 1) != 0;
        KeyDef k;
        if (Keys2.ByScan.TryGetValue(sc | (ext ? 0x100 : 0), out k)) return k.Name;
        if (Keys2.ByScan.TryGetValue(sc, out k)) return k.Name;
        return null;
    }
    public static List<string> Mods() {
        var m = new List<string>();
        if (Native.GetKeyState(0x11) < 0) m.Add("C");
        if (Native.GetKeyState(0x10) < 0) m.Add("Shift");
        if (Native.GetKeyState(0x12) < 0) m.Add("Alt");
        if (Native.GetKeyState(0x5B) < 0 || Native.GetKeyState(0x5C) < 0) m.Add("Super");
        return m;
    }
    public static string Join(List<string> mods, string name) { var l = new List<string>(mods); l.Add(name); return string.Join("-", l); }
}

class AddProgramForm : Form {
    public List<string> Chosen = new List<string>();
    ListBox list; TextBox tb; List<string> exes = new List<string>();
    public AddProgramForm() {
        Text = Tr.T("Add program"); FormBorderStyle = FormBorderStyle.FixedDialog; MaximizeBox = MinimizeBox = false; ShowInTaskbar = false;
        StartPosition = FormStartPosition.CenterParent; ClientSize = new Size(520, 470); BackColor = Th.Bg; ForeColor = Th.Fg; Font = Th.Base;
        HandleCreated += (s, e) => Th.TitleBar(this);
        var l = new Label { Text = Tr.T("Pick from what is open right now. Start the game first if it is not listed."), Location = new Point(16, 12), Size = new Size(488, 40) };
        list = new ListBox { Location = new Point(16, 56), Size = new Size(488, 260), SelectionMode = SelectionMode.MultiExtended, IntegralHeight = false }; Th.Style(list);
        foreach (var pr in Process.GetProcesses().OrderBy(x => x.ProcessName)) {
            try {
                if (pr.MainWindowHandle == IntPtr.Zero || string.IsNullOrEmpty(pr.MainWindowTitle)) continue;
                string exe = pr.ProcessName + ".exe";
                if (exe.Equals("Hypermouse.exe", StringComparison.OrdinalIgnoreCase) || exes.Contains(exe)) continue;
                exes.Add(exe); list.Items.Add(pr.MainWindowTitle + "   —   " + exe);
            } catch (Exception) { }
        }
        if (exes.Count == 0) list.Items.Add(Tr.T("No open windows found"));
        var l2 = new Label { Text = Tr.T("Programs (.exe)") + ":", Location = new Point(16, 328), AutoSize = true };
        tb = new TextBox { Location = new Point(16, 352), Width = 380 }; Th.Style(tb);
        var cue = Tr.T("Type the program's file name, e.g. game.exe");
        new ToolTip().SetToolTip(tb, cue);
        var browse = Th.Button(Tr.T("Browse…"), false); browse.Location = new Point(404, 348);
        browse.Click += (s, e) => {
            using (var d = new OpenFileDialog { Filter = "*.exe|*.exe" }) if (d.ShowDialog(this) == DialogResult.OK) tb.Text = Path.GetFileName(d.FileName);
        };
        var pick = Th.Button(Tr.T("Pick window…"), false); pick.Location = new Point(16, 392);
        pick.Click += (s, e) => PickWindow(pick);
        var ok = Th.Button(Tr.T("Add"), true); ok.Click += (s, e) => {
            foreach (int i in list.SelectedIndices) if (i < exes.Count) Chosen.Add(exes[i]);
            foreach (var x in tb.Text.Split(',')) if (x.Trim().Length > 0) Chosen.Add(x.Trim());
            if (Chosen.Count > 0) DialogResult = DialogResult.OK;
        };
        var cancel = Th.Button(Tr.T("Cancel"), false); cancel.DialogResult = DialogResult.Cancel;
        var fl = new FlowLayoutPanel { FlowDirection = FlowDirection.RightToLeft, Dock = DockStyle.Bottom, Height = 48, Padding = new Padding(8) };
        fl.Controls.Add(ok); fl.Controls.Add(cancel);
        Controls.AddRange(new Control[] { l, list, l2, tb, browse, pick, fl });
        list.DoubleClick += (s, e) => ok.PerformClick();
        CancelButton = cancel;
    }
    void PickWindow(Button b) {
        b.Enabled = false; b.Text = Tr.T("Click on the program's window now…");
        var me = Process.GetCurrentProcess().Id;
        var t = new System.Windows.Forms.Timer { Interval = 3000 };
        t.Tick += (s, e) => {
            t.Stop(); t.Dispose();
            IntPtr h = Native.GetForegroundWindow(); uint pid; Native.GetWindowThreadProcessId(h, out pid);
            string exe = pid != me ? Native.ExeOf(h) : null;
            b.Enabled = true; b.Text = Tr.T("Pick window…");
            Activate();
            if (exe == null) { MessageBox.Show(this, Tr.T("No window picked – switch to the program within 3 seconds"), "Hypermouse"); return; }
            tb.Text = exe;
        };
        t.Start();
    }
}

// A key or a common action/click: click to press a key, ▾ for a list.
class KeyPicker : FlowLayoutPanel {
    public object Value; Button btn; BindDialog dlg; bool allowSelf, allowClicks;
    public KeyPicker(BindDialog d, object value, bool self, bool clicks) {
        dlg = d; Value = value; allowSelf = self; allowClicks = clicks;
        AutoSize = true; WrapContents = false; BackColor = Color.Transparent; Margin = new Padding(0);
        btn = Th.Button("", false); btn.Click += (s, e) => dlg.StartCapture(this);
        var more = Th.Button("▾", false); more.AutoSize = false; more.Size = new Size(30, btn.PreferredSize.Height);
        var m = new ContextMenuStrip();
        if (allowSelf) m.Items.Add(Tr.T("Normal button"), null, (s, e) => Set("self"));
        if (allowClicks) foreach (var c in Model.Clicks) { string id = c[0]; m.Items.Add(Tr.T(c[1]), null, (s, e) => Set(J.Obj("type", "click", "click", id))); }
        foreach (var a in Model.Actions) { string id = a[0]; m.Items.Add(Tr.T(a[1]), null, (s, e) => Set(J.Obj("type", "action", "id", id))); }
        more.Click += (s, e) => m.Show(more, new Point(0, more.Height));
        new ToolTip().SetToolTip(more, Tr.T("Pick from a list"));
        Controls.Add(btn); Controls.Add(more);
        Refresh2();
    }
    public void Set(object v) { Value = v; Refresh2(); }
    public void Refresh2() { btn.Text = dlg.Cap == (object)this ? Tr.T("Press a key…") : (Value == null ? Tr.T("Choose") : Model.SimpleLabel(Value)); }
}

class BindDialog : Form {
    public object Result;
    public object Cap;   // "key" | "macro" | "turbo" | KeyPicker
    static readonly string[][] Basic = { new[] { "action", "Common action" }, new[] { "key", "Key or shortcut" }, new[] { "click", "Mouse click" }, new[] { "disable", "Do nothing (disable button)" }, new[] { "script", "Run command / script" } };
    static readonly string[][] Advanced = { new[] { "taphold", "Tap / hold (two actions)" }, new[] { "toggle", "Hold down (press again to let go)" },
        new[] { "macro", "Macro (several keys)" }, new[] { "turbo", "Turbo (hold = repeat)" }, new[] { "text", "Type text" },
        new[] { "nextprofile", "Switch to next profile" } };
    List<string[]> types = new List<string[]>();
    ComboBox kind, act, clk;
    Dictionary<string, Panel> panels = new Dictionary<string, Panel>();
    Panel body;
    string key, tkey; List<string> steps = new List<string>(); List<long> delays = new List<long>(); Stopwatch lastT;
    Button keyBtn, tkeyBtn, recBtn; Label stepsL; Toggle timed; NumericUpDown delay, rate, holdMs; TextBox txt, cmd;
    KeyPicker tap, hold, tog;
    Label err;

    public BindDialog(string title, object value, bool allowHold) {
        Text = title; FormBorderStyle = FormBorderStyle.FixedDialog; MaximizeBox = MinimizeBox = false; ShowInTaskbar = false;
        StartPosition = FormStartPosition.CenterParent; ClientSize = new Size(520, 400); BackColor = Th.Bg; ForeColor = Th.Fg; Font = Th.Base; KeyPreview = true;
        HandleCreated += (s, e) => Th.TitleBar(this);
        string t = J.Type(value) ?? "action";
        var vd = J.D(value) ?? new Dictionary<string, object>();
        if (t == "key") key = J.S(value);
        if (t == "turbo") tkey = J.S(J.Get(vd, "key"));
        if (t == "macro") {
            steps = (J.L(J.Get(vd, "steps")) ?? new List<object>()).Select(x => J.S(x)).Where(x => x != null).ToList();
            delays = (J.L(J.Get(vd, "delays")) ?? new List<object>()).Select(x => J.N(x, 0)).ToList();
        }
        foreach (var x in Basic) types.Add(x);
        foreach (var x in Advanced) if ((Model.SetB("advanced") || x[0] == t) && (allowHold || (x[0] != "turbo" && x[0] != "taphold"))) types.Add(x);

        var top = new Row(Tr.T("Action"), null) { Dock = DockStyle.Top };
        kind = new ComboBox { DropDownStyle = ComboBoxStyle.DropDownList, Width = 290 }; Th.Style(kind);
        foreach (var x in types) kind.Items.Add(Tr.T(x[1]));
        kind.SelectedIndex = Math.Max(0, types.FindIndex(x => x[0] == t));
        kind.SelectedIndexChanged += (s, e) => ShowKind();
        top.Add(kind);
        body = new Panel { Dock = DockStyle.Fill, Padding = new Padding(0, 10, 0, 0), BackColor = Th.Bg };
        var bottom = new FlowLayoutPanel { FlowDirection = FlowDirection.RightToLeft, Dock = DockStyle.Bottom, Height = 50, Padding = new Padding(8), BackColor = Th.Bg };
        var save = Th.Button(Tr.T("Save"), true); save.Click += (s, e) => DoSave();
        var cancel = Th.Button(Tr.T("Cancel"), false); cancel.Click += (s, e) => { DialogResult = DialogResult.Cancel; };
        err = new Label { AutoSize = true, ForeColor = Th.Danger, Margin = new Padding(3, 10, 12, 0) };
        bottom.Controls.Add(save); bottom.Controls.Add(cancel); bottom.Controls.Add(err);
        Controls.Add(body); Controls.Add(top); Controls.Add(bottom);
        Padding = new Padding(14, 14, 14, 0);

        // common action
        act = new ComboBox { DropDownStyle = ComboBoxStyle.DropDownList, Width = 260, MaxDropDownItems = 16 }; Th.Style(act);
        foreach (var a in Model.Actions) act.Items.Add(Tr.T(a[1]));
        act.SelectedIndex = Math.Max(0, Array.FindIndex(Model.Actions, a => t == "action" && a[0] == J.S(J.Get(vd, "id"))));
        Section("action", null, new Row(Tr.T("Does"), null).Add(act));
        // click
        clk = new ComboBox { DropDownStyle = ComboBoxStyle.DropDownList, Width = 200 }; Th.Style(clk);
        foreach (var c in Model.Clicks) clk.Items.Add(Tr.T(c[1]));
        int ci = Array.FindIndex(Model.Clicks, c => t == "click" && c[0] == J.S(J.Get(vd, "click"))); clk.SelectedIndex = ci >= 0 ? ci : 1;
        Section("click", null, new Row(Tr.T("Click"), null).Add(clk));
        // key
        keyBtn = Th.Button("", false); keyBtn.Click += (s, e) => StartCapture("key");
        Section("key", Tr.T("Click the button, then press the key or combination."), new Row(Tr.T("Sends"), null).Add(keyBtn));
        // text
        txt = new TextBox { Width = 300, Text = t == "text" ? (J.S(J.Get(vd, "text")) ?? "").Replace("\n", "\\n") : "" }; Th.Style(txt);
        Section("text", Tr.T("Text to type") + " (\\n = Enter)", new Row(Tr.T("Text to type"), null).Add(txt));
        // disable / next profile
        Section("disable", Tr.T("The button does nothing in this profile's programs."));
        Section("nextprofile", Tr.T("Switches between the profiles that share the program you are in. ") + Tr.T("Make several profiles for the same program to use it."));
        // tap/hold
        tap = new KeyPicker(this, t == "taphold" ? (J.Get(vd, "tap") ?? "self") : "self", true, true);
        hold = new KeyPicker(this, t == "taphold" ? J.Get(vd, "hold") : null, false, true);
        holdMs = new NumericUpDown { Minimum = 100, Maximum = 1500, Increment = 50, Width = 80, Value = t == "taphold" ? Math.Max(100, Math.Min(1500, J.N(J.Get(vd, "ms"), 300))) : 300 }; Th.Style(holdMs);
        Section("taphold", Tr.T("A quick press does one thing, holding the button does another."),
            new Row(Tr.T("Tap"), null).Add(tap), new Row(Tr.T("Hold"), null).Add(hold), new Row(Tr.T("Hold longer than (ms)"), null).Add(holdMs));
        // toggle
        tog = new KeyPicker(this, t == "toggle" ? J.Get(vd, "key") : null, false, false);
        Section("toggle", Tr.T("Press once and the key stays held down (great for auto-walk). ") + Tr.T("Press again to let go."), new Row(Tr.T("Holds down"), null).Add(tog));
        // macro
        recBtn = Th.Button("", false); recBtn.Click += (s, e) => { if ((Cap as string) == "macro") StopCapture(); else { lastT = null; StartCapture("macro"); } };
        var undo = Th.Button("⌫", false); new ToolTip().SetToolTip(undo, Tr.T("Remove last key"));
        undo.Click += (s, e) => { if (steps.Count > 0) steps.RemoveAt(steps.Count - 1); while (delays.Count > Math.Max(0, steps.Count - 1)) delays.RemoveAt(delays.Count - 1); UpdateLabels(); };
        var clear = Th.Button("✕", false); new ToolTip().SetToolTip(clear, Tr.T("Clear"));
        clear.Click += (s, e) => { steps.Clear(); delays.Clear(); UpdateLabels(); };
        stepsL = new Label { AutoSize = false, Height = 60, ForeColor = Th.Fg, BackColor = Th.Card, Padding = new Padding(10, 6, 10, 6), Dock = DockStyle.Top };
        timed = new Toggle { On = delays.Count > 0 }; timed.Changed += (s, e) => delayRow.Visible = !timed.On;
        delay = new NumericUpDown { Minimum = 0, Maximum = 2000, Increment = 10, Width = 80, Value = t == "macro" ? Math.Min(2000, J.N(J.Get(vd, "delay"), 50)) : Math.Min(2000, Model.SetN("macro_delay")) }; Th.Style(delay);
        delayRow = new Row(Tr.T("Pause between keys (ms)"), null).Add(delay); delayRow.Visible = !timed.On;
        Section("macro", Tr.T("Click Record and press the keys one after another. ") + Tr.T("Esc or Stop ends the recording."),
            stepsL, new Row(Tr.T("Keys in order"), null).Add(clear).Add(undo).Add(recBtn),
            new Row(Tr.T("Record my pauses"), Tr.T("Keep the pauses exactly as you press the keys")).Add(timed), delayRow);
        // turbo
        tkeyBtn = Th.Button("", false); tkeyBtn.Click += (s, e) => StartCapture("turbo");
        rate = new NumericUpDown { Minimum = 1, Maximum = 30, Width = 80, Value = t == "turbo" ? Math.Max(1, Math.Min(30, J.N(J.Get(vd, "rate"), 10))) : Math.Max(1, Math.Min(30, Model.SetN("turbo_rate"))) }; Th.Style(rate);
        Section("turbo", Tr.T("While you hold the mouse button, the key is pressed again and ") + Tr.T("again – like a turbo button. It stops when you let go."),
            new Row(Tr.T("Repeats"), null).Add(tkeyBtn), new Row(Tr.T("Presses per second"), null).Add(rate));
        // script
        cmd = new TextBox { Width = 260, Text = t == "script" ? J.S(J.Get(vd, "command")) ?? "" : "" }; Th.Style(cmd);
        var pick = Th.Button("📂", false); new ToolTip().SetToolTip(pick, Tr.T("Choose a script file"));
        pick.Click += (s, e) => { using (var d = new OpenFileDialog { Title = Tr.T("Choose a script") }) if (d.ShowDialog(this) == DialogResult.OK) cmd.Text = "\"" + d.FileName + "\""; };
        Section("script", Tr.T("Runs a command or a script file when you press the button (with cmd, as you)."), new Row(Tr.T("Command"), null).Add(pick).Add(cmd));

        UpdateLabels(); ShowKind();
    }
    Row delayRow;

    void Section(string id, string desc, params Control[] items) {
        var p = new Panel { Dock = DockStyle.Fill, BackColor = Th.Bg, Visible = false };
        var inner = new FlowLayoutPanel { Dock = DockStyle.Fill, FlowDirection = FlowDirection.TopDown, WrapContents = false, BackColor = Th.Bg, AutoScroll = true };
        if (desc != null) {
            var l = new Label { Text = desc, ForeColor = Th.Dim, AutoSize = false, Width = 470 };
            l.Height = TextRenderer.MeasureText(desc, Th.Base, new Size(462, 0), TextFormatFlags.WordBreak).Height + 10;
            inner.Controls.Add(l);
        }
        foreach (var c in items) { c.Width = 470; inner.Controls.Add(c); }
        p.Controls.Add(inner); body.Controls.Add(p); panels[id] = p;
    }
    string Kind { get { return types[Math.Max(0, kind.SelectedIndex)][0]; } }
    void ShowKind() {
        StopCapture();
        foreach (var kv in panels) kv.Value.Visible = kv.Key == Kind;
        err.Text = "";
        int h = Kind == "macro" ? 470 : Kind == "taphold" || Kind == "turbo" ? 380 : 300;
        ClientSize = new Size(ClientSize.Width, h);
    }
    public void StartCapture(object what) { Cap = what; UpdateLabels(); }
    void StopCapture() { Cap = null; UpdateLabels(); }
    void UpdateLabels() {
        if (tap == null || tog == null || hold == null) return;
        tap.Refresh2(); hold.Refresh2(); tog.Refresh2();
        keyBtn.Text = (Cap as string) == "key" ? Tr.T("Press a key…") : (key != null ? Model.Pretty(key) : Tr.T("Choose key"));
        tkeyBtn.Text = (Cap as string) == "turbo" ? Tr.T("Press a key…") : (tkey != null ? Model.Pretty(tkey) : Tr.T("Choose key"));
        string s = string.Join(" → ", steps.Select(x => Model.Pretty(x)));
        stepsL.Text = s.Length > 0 ? s : ((Cap as string) == "macro" ? Tr.T("Press keys…") : Tr.T("No keys yet"));
        bool rec = (Cap as string) == "macro";
        recBtn.Text = rec ? Tr.T("Stop") : Tr.T("Record");
        recBtn.BackColor = rec ? Th.Danger : Th.Btn; recBtn.ForeColor = rec ? Color.White : Th.Fg;
    }
    protected override bool ProcessCmdKey(ref Message msg, Keys keyData) {
        if (Cap != null && (msg.Msg == 0x100 || msg.Msg == 0x104)) {
            if (((msg.LParam.ToInt64() >> 30) & 1) != 0) return true;   // auto-repeat
            string name = KeyCapture.Name(msg.LParam);
            var mods = KeyCapture.Mods();
            if (name == "KEY_ESC" && mods.Count == 0) { StopCapture(); return true; }
            if (name == null || Keys2.Modifiers.Contains(name)) return true;
            string combo = KeyCapture.Join(mods, name);
            if (Cap is KeyPicker) { var kp = (KeyPicker)Cap; Cap = null; kp.Set(combo); UpdateLabels(); }
            else if ((string)Cap == "key") { key = combo; StopCapture(); }
            else if ((string)Cap == "turbo") { tkey = combo; StopCapture(); }
            else if ((string)Cap == "macro") {
                if (steps.Count > 0 && lastT != null) {
                    while (delays.Count > steps.Count - 1) delays.RemoveAt(delays.Count - 1);
                    while (delays.Count < steps.Count - 1) delays.Add(J.N(delay.Value, 50));
                    delays.Add(lastT.ElapsedMilliseconds);
                }
                lastT = Stopwatch.StartNew();
                steps.Add(combo); UpdateLabels();
            }
            return true;
        }
        if (Cap == null && keyData == Keys.Escape) { DialogResult = DialogResult.Cancel; return true; }
        return base.ProcessCmdKey(ref msg, keyData);
    }
    void DoSave() {
        object v = null;
        switch (Kind) {
            case "key": v = key; break;
            case "macro":
                if (steps.Count > 0) {
                    var d = J.Obj("type", "macro", "steps", steps.Cast<object>().ToList(), "delay", (long)delay.Value);
                    if (timed.On && delays.Count == steps.Count - 1 && steps.Count > 1) d["delays"] = delays.Cast<object>().ToList();
                    v = d;
                }
                break;
            case "taphold":
                if (hold.Value == null) { err.Text = Tr.T("Hold") + ": " + Tr.T("Choose"); return; }
                v = J.Obj("type", "taphold", "tap", tap.Value ?? "self", "hold", hold.Value, "ms", (long)holdMs.Value); break;
            case "toggle": {
                object tv = tog.Value; string combo = J.S(tv);
                var a = J.D(tv) != null ? Model.Action(J.S(J.Get(J.D(tv), "id"))) : null;
                if (a != null) combo = a[2];
                v = string.IsNullOrEmpty(combo) ? null : J.Obj("type", "toggle", "key", combo); break;
            }
            case "nextprofile": v = J.Obj("type", "nextprofile"); break;
            case "turbo": v = tkey != null ? J.Obj("type", "turbo", "key", tkey, "rate", (long)rate.Value) : null; break;
            case "action": v = J.Obj("type", "action", "id", Model.Actions[Math.Max(0, act.SelectedIndex)][0]); break;
            case "click": v = J.Obj("type", "click", "click", Model.Clicks[Math.Max(0, clk.SelectedIndex)][0]); break;
            case "disable": v = J.Obj("type", "disable"); break;
            case "text": { string raw = txt.Text.Replace("\\n", "\n"); v = raw.Length > 0 ? J.Obj("type", "text", "text", raw) : null; break; }
            default: { string c = cmd.Text.Trim(); v = c.Length > 0 ? J.Obj("type", "script", "command", c) : null; break; }
        }
        Result = v; DialogResult = DialogResult.OK;
    }
}

static class Program {
    [DllImport("user32.dll")] static extern bool SetProcessDPIAware();
    [STAThread]
    static void Main(string[] args) {
        bool created;
        using (var mutex = new Mutex(true, "Hypermouse-io.github.dazfasta", out created)) {
            var showEv = new EventWaitHandle(false, EventResetMode.AutoReset, "Hypermouse-show-io.github.dazfasta");
            if (!created) { showEv.Set(); return; }
            try { SetProcessDPIAware(); } catch (Exception) { }
            Application.EnableVisualStyles(); Application.SetCompatibleTextRenderingDefault(false);
            if (args.Contains("--debug")) Dbg.File_ = Path.Combine(Path.GetTempPath(), "hypermouse-debug.log");
            Model.Load(); Th.Apply();
            foreach (var o in J.L(Model.Setting("keypads")) ?? new List<object>()) if (J.S(o) != null) Intercept.Enabled.Add(J.S(o));
            foreach (var o in J.L(Model.Setting("keypads_off")) ?? new List<object>()) if (J.S(o) != null) Intercept.Disabled.Add(J.S(o));
            Intercept.Start();
            var f = new MainForm();
            Engine.Start();
            var h = f.Handle;   // create the window (hotkey, BeginInvoke) even when starting hidden
            new Thread(() => { while (showEv.WaitOne()) { try { f.BeginInvoke(new Action(f.ShowMain)); } catch (Exception) { } } }) { IsBackground = true }.Start();
            Engine.AllowInjected = args.Contains("--test-allow-injected");   // only for automated tests
            if (!args.Contains("--tray")) f.Show();
            Application.Run();
        }
    }
}

// ---------------- updates: asks GitHub at most every 3 hours (cached), so it costs nothing on a slow computer ----------------
static class Updater {
    public const string Repo = "Dazfasta/hypermouse";
    static string Cache { get { return Path.Combine(Model.Dir, "update.json"); } }
    static Version V(string s) { Version v; return Version.TryParse((s ?? "").Trim().TrimStart('v'), out v) ? v : new Version(0, 0); }
    static double Now { get { return (DateTime.UtcNow - new DateTime(1970, 1, 1)).TotalSeconds; } }
    static System.Net.WebClient Web() {
        System.Net.ServicePointManager.SecurityProtocol = (System.Net.SecurityProtocolType)3072;   // TLS 1.2
        var wc = new System.Net.WebClient(); wc.Headers["User-Agent"] = "Hypermouse"; return wc;
    }
    // -> the newest version on GitHub if it is newer than this one, else null
    public static string Newer(bool force) {
        Dictionary<string, object> c = null;
        try { c = J.D(Json.Parse(File.ReadAllText(Cache, System.Text.Encoding.UTF8))); } catch (Exception) { }
        double at = c != null ? J.N(J.Get(c, "at"), 0) : 0;
        string latest = c != null ? J.S(J.Get(c, "latest")) : null;
        if (force || Now - at > 3 * 3600) {
            try {
                using (var wc = Web()) {
                    wc.Headers["Accept"] = "application/vnd.github+json";
                    latest = (J.S(J.Get(J.D(Json.Parse(wc.DownloadString("https://api.github.com/repos/" + Repo + "/releases/latest"))), "tag_name")) ?? "").TrimStart('v');
                }
                at = Now;
            } catch (Exception) { at = Now - 2 * 3600; }   // offline: try again in an hour
            try { Directory.CreateDirectory(Model.Dir); File.WriteAllText(Cache, Json.Write(J.Obj("at", (long)at, "latest", latest ?? "")), System.Text.Encoding.UTF8); } catch (Exception) { }
        }
        return !string.IsNullOrEmpty(latest) && V(latest) > V(Model.Version) ? latest : null;
    }
    // Downloads the new Hypermouse-Windows.zip and starts a hidden helper that swaps the exe once this one has quit,
    // then starts the new one. Throws (and changes nothing) if anything goes wrong before the swap.
    public static void Install(string ver) {
        string exe = Application.ExecutablePath, dir = Path.GetDirectoryName(exe);
        string probe = Path.Combine(dir, ".hypermouse-write-test");
        File.WriteAllText(probe, ""); File.Delete(probe);   // the folder must be writable (not Program Files)
        string tmp = Path.Combine(Path.GetTempPath(), "hypermouse-update-" + ver);
        if (Directory.Exists(tmp)) Directory.Delete(tmp, true);
        Directory.CreateDirectory(tmp);
        string zip = Path.Combine(tmp, "Hypermouse-Windows.zip"), x = Path.Combine(tmp, "x");
        using (var wc = Web()) wc.DownloadFile("https://github.com/" + Repo + "/releases/download/v" + ver + "/Hypermouse-Windows.zip", zip);
        System.IO.Compression.ZipFile.ExtractToDirectory(zip, x);
        string neu = Path.Combine(x, "Hypermouse.exe");
        if (!File.Exists(neu) || new FileInfo(neu).Length < 50000) throw new Exception("Hypermouse.exe is missing in the download");
        Func<string, string> q = t => "'" + t.Replace("'", "''") + "'";
        string ps = "Wait-Process -Id " + Process.GetCurrentProcess().Id + " -ErrorAction SilentlyContinue; " +
            "for ($i = 0; $i -lt 40; $i++) { try { Copy-Item -LiteralPath " + q(neu) + " -Destination " + q(exe) + " -Force -ErrorAction Stop; break } catch { Start-Sleep -Milliseconds 250 } }; " +
            "Start-Process -FilePath " + q(exe) + "; Remove-Item -LiteralPath " + q(tmp) + " -Recurse -Force -ErrorAction SilentlyContinue";
        Process.Start(new ProcessStartInfo("powershell.exe", "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -EncodedCommand " +
            Convert.ToBase64String(System.Text.Encoding.Unicode.GetBytes(ps))) { UseShellExecute = false, CreateNoWindow = true });
    }
}
