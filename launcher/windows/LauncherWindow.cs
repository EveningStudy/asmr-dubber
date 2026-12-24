using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Threading;
using System.Windows.Forms;

namespace ASMRDubberLauncher
{
    // The application window: start-up progress first, then the interface; tray icon while running.
    internal sealed class MainForm : Form
    {
        private readonly Backend backend;
        private readonly StartPanel start;
        private readonly NotifyIcon tray;
        private readonly RegisteredWaitHandle showWait;
        private readonly bool useBrowser;
        private WebPane pane;
        private string serverUrl = "";
        private int activeTasks;
        private bool exiting;
        private bool explainedTray;

        internal bool RestartRequested { get; private set; }

        internal MainForm(Backend backend, EventWaitHandle show)
        {
            this.backend = backend;
            useBrowser = Program.BrowserMode || WebViewLibraries.RuntimeVersion().Length == 0;
            Text = "ASMR Dubber";
            Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
            Font = new Font("Microsoft YaHei UI", 9f);
            AutoScaleDimensions = new SizeF(96f, 96f);
            AutoScaleMode = AutoScaleMode.Dpi;
            BackColor = NativeShell.WindowColor(NativeShell.DarkTheme);
            ForeColor = NativeShell.DarkTheme ? Color.FromArgb(234, 229, 230) : Color.FromArgb(38, 34, 35);
            MinimumSize = new Size(480, 360);
            StartPosition = FormStartPosition.CenterScreen;
            ClientSize = useBrowser ? new Size(640, 420) : new Size(1360, 860);

            start = new StartPanel(BackColor, ForeColor, Icon);
            start.Dock = DockStyle.Fill;
            start.RetryRequested += delegate { start.Begin(); backend.Start(); };
            Controls.Add(start);

            tray = new NotifyIcon();
            tray.Icon = Icon;
            tray.Text = "ASMR Dubber";
            tray.ContextMenuStrip = TrayMenu();
            tray.DoubleClick += delegate { ShowInterface(); };
            tray.BalloonTipClicked += delegate { ShowInterface(); };
            tray.Visible = true;

            backend.Status += delegate(string text) { Post(delegate { start.SetStatus(text); }); };
            backend.Output += delegate(string text) { Post(delegate { start.AddLine(text); }); };
            backend.Ready += delegate(string url) { Post(delegate { OnReady(url); }); };
            backend.Stopped += delegate(string text) { Post(delegate { OnStopped(text); }); };
            showWait = ThreadPool.RegisterWaitForSingleObject(
                show, delegate { Post(ShowInterface); }, null, Timeout.Infinite, false);
        }

        private void Post(Action action)
        {
            if (!IsHandleCreated || IsDisposed) return;
            try
            {
                BeginInvoke(action);
            }
            catch (InvalidOperationException)
            {
                // The window closed while a background thread was reporting.
            }
        }

        private ContextMenuStrip TrayMenu()
        {
            ContextMenuStrip menu = new ContextMenuStrip();
            menu.Items.Add(Program.T("打开 ASMR Dubber", "Open ASMR Dubber"), null, delegate { ShowInterface(); });
            menu.Items.Add(Program.T("用浏览器打开", "Open in the browser"), null, delegate
            {
                if (serverUrl.Length > 0) Program.OpenExternal(serverUrl);
            });
            menu.Items.Add(Program.T("打开日志文件夹", "Open the log folder"), null, delegate { OpenLogs(); });
            menu.Items.Add(new ToolStripSeparator());
            menu.Items.Add(Program.T("退出", "Quit"), null, delegate { RequestExit(true); });
            return menu;
        }

        internal static void OpenLogs()
        {
            Directory.CreateDirectory(Backend.LogDirectory);
            Program.OpenExternal(Backend.LogDirectory);
        }

        protected override void OnHandleCreated(EventArgs e)
        {
            base.OnHandleCreated(e);
            NativeShell.ApplyTitleBar(this, NativeShell.DarkTheme);
        }

        protected override void OnLoad(EventArgs e)
        {
            base.OnLoad(e);
            if (!useBrowser) WindowMemory.Restore(this);
            start.Begin();
            backend.Start();
            if (!useBrowser) CreatePane();
        }

        private void CreatePane()
        {
            pane = new WebPane(Path.Combine(Program.Root, ".asmr-dubber", "runtime", "webview2"));
            pane.BackColor = BackColor;
            pane.Dock = DockStyle.Fill;
            pane.Shown += delegate { start.Visible = false; pane.BringToFront(); pane.FocusPage(); };
            pane.Message += OnPageMessage;
            pane.Failed += OnPaneFailed;
            Controls.Add(pane);
            start.BringToFront();
            pane.Prepare();
        }

        protected override void WndProc(ref Message message)
        {
            if (message.Msg == NativeShell.DpiChanged) NativeShell.ResizeForDpi(this, ref message);
            base.WndProc(ref message);
        }

        private void OnReady(string url)
        {
            serverUrl = url;
            if (useBrowser)
            {
                Hide();
                if (Program.OpensBrowser) Program.OpenExternal(url);
                Balloon("ASMR Dubber", Program.T(
                    "已在后台运行。右键点这个图标可以重新打开界面或退出。",
                    "Running in the background. Right-click this icon to open the interface or quit."), false);
                return;
            }
            pane.Open(url);
        }

        private void OnPaneFailed(string reason)
        {
            // The work continues in the service; only the way to look at it changes.
            Program.OpenExternal(serverUrl);
            start.Visible = true;
            start.BringToFront();
            start.Finish(Program.T(
                "内置窗口打不开（" + reason + "），已改用浏览器打开。关闭这个窗口会退出程序。",
                "The built-in window failed (" + reason + "); the browser is used instead. Closing this window quits the program."), false);
        }

        private void OnStopped(string text)
        {
            if (exiting) return;
            SetActiveTasks(0, null);
            start.Visible = true;
            start.BringToFront();
            start.Finish(text, true);
            ShowWindow();
        }

        private void OnPageMessage(Dictionary<string, object> message)
        {
            string type = Value(message, "type") as string;
            if (type == "progress")
            {
                SetActiveTasks(Convert.ToInt32(Value(message, "active") ?? 0), Value(message, "percent"));
                string label = Value(message, "label") as string ?? "";
                Text = label + "ASMR Dubber";
                tray.Text = Text.Length > 63 ? Text.Substring(0, 63) : Text;
            }
            else if (type == "notify")
            {
                if (NativeShell.GetForegroundWindow() == Handle) return;
                if (Visible) NativeShell.Flash(this);
                Balloon(
                    Value(message, "title") as string,
                    Value(message, "body") as string,
                    true.Equals(Value(message, "error")));
            }
            else if (type == "theme")
            {
                NativeShell.ApplyTitleBar(this, true.Equals(Value(message, "dark")));
            }
            else if (type == "quit")
            {
                RequestExit(true);
            }
            else if (type == "restart")
            {
                RestartRequested = true;
                RequestExit(false);
            }
        }

        private static object Value(Dictionary<string, object> message, string key)
        {
            object value;
            return message.TryGetValue(key, out value) ? value : null;
        }

        private void SetActiveTasks(int active, object percent)
        {
            activeTasks = active;
            NativeShell.Progress state = active == 0
                ? NativeShell.Progress.None
                : percent == null ? NativeShell.Progress.Unknown : NativeShell.Progress.Normal;
            NativeShell.ShowProgress(this, state, percent == null ? 0 : Convert.ToInt32(percent));
        }

        private void Balloon(string title, string body, bool error)
        {
            tray.ShowBalloonTip(
                5000,
                string.IsNullOrEmpty(title) ? "ASMR Dubber" : title,
                string.IsNullOrEmpty(body) ? " " : body,
                error ? ToolTipIcon.Warning : ToolTipIcon.None);
        }

        private void ShowInterface()
        {
            if (exiting) return;
            if (useBrowser && serverUrl.Length > 0)
            {
                Program.OpenExternal(serverUrl);
                return;
            }
            ShowWindow();
        }

        private void ShowWindow()
        {
            Show();
            if (WindowState == FormWindowState.Minimized) WindowState = FormWindowState.Normal;
            NativeShell.SetForegroundWindow(Handle);
        }

        protected override void OnFormClosing(FormClosingEventArgs e)
        {
            if (!exiting)
            {
                if (e.CloseReason == CloseReason.WindowsShutDown)
                {
                    exiting = true;
                    // Windows only waits a few seconds; finished sentences are already on disk.
                    if (backend.Owned) backend.Stop(3000);
                }
                else
                {
                    e.Cancel = true;
                    RequestExit(false);
                }
            }
            base.OnFormClosing(e);
        }

        // explicitQuit: chosen from a menu, so "keep running in the background" is not offered first.
        private void RequestExit(bool explicitQuit)
        {
            if (exiting) return;
            bool working = activeTasks > 0 || backend.Preparing;
            if (working && !RestartRequested)
            {
                ShowWindow();
                CloseChoice choice = CloseDialog.Ask(this, backend.Preparing, explicitQuit);
                if (choice == CloseChoice.Cancel) return;
                if (choice == CloseChoice.Background)
                {
                    HideToTray();
                    return;
                }
            }
            exiting = true;
            if (!useBrowser) WindowMemory.Save(this);
            Hide();
            // An attached window is only a viewer; the service belongs to someone else.
            bool stopService = backend.Owned || explicitQuit || backend.Preparing;
            Thread worker = new Thread(delegate()
            {
                if (stopService) backend.Stop(10000);
                Post(Close);
            });
            worker.Start();
        }

        private void HideToTray()
        {
            Hide();
            if (explainedTray) return;
            explainedTray = true;
            Balloon("ASMR Dubber", Program.T(
                "任务在后台继续。点右下角的图标可以重新打开。",
                "Tasks continue in the background. Click the tray icon to open the window again."), false);
        }

        protected override void Dispose(bool disposing)
        {
            if (disposing)
            {
                showWait.Unregister(null);
                tray.Visible = false;
                tray.Dispose();
            }
            base.Dispose(disposing);
        }
    }
}
