using System;
using System.Drawing;
using System.Globalization;
using System.IO;
using System.Windows.Forms;

namespace ASMRDubberLauncher
{
    // Start-up and error page. A normal start only shows the icon for a moment; text appears
    // when it takes longer, the log when something needs attention.
    internal sealed class StartPanel : Panel
    {
        private const int KeptLines = 400;
        private const int TextAfter = 1500;
        private const int LogAfter = 8000;
        private readonly Label status = new Label();
        private readonly ProgressBar progress = new ProgressBar();
        private readonly TextBox log = new TextBox();
        private readonly Button retry = new Button();
        private readonly FlowLayoutPanel buttons = new FlowLayoutPanel();
        private readonly Timer clock = new Timer();
        private int elapsed;
        private int lines;

        internal event Action RetryRequested;

        internal StartPanel(Color background, Color foreground, Icon icon)
        {
            Padding = new Padding(40, 36, 40, 28);
            PictureBox picture = new PictureBox();
            using (Icon large = new Icon(icon, 64, 64)) picture.Image = large.ToBitmap();
            picture.SizeMode = PictureBoxSizeMode.Zoom;
            picture.Size = new Size(56, 56);
            picture.Anchor = AnchorStyles.Bottom;
            status.AutoSize = true;
            status.MaximumSize = new Size(900, 0);
            status.TextAlign = ContentAlignment.MiddleCenter;
            status.Anchor = AnchorStyles.Top;
            status.Margin = new Padding(3, 16, 3, 12);
            progress.Style = ProgressBarStyle.Marquee;
            progress.Anchor = AnchorStyles.Top;
            progress.Size = new Size(220, 4);
            log.Multiline = true;
            log.ReadOnly = true;
            log.WordWrap = false;
            log.ScrollBars = ScrollBars.Both;
            log.BorderStyle = BorderStyle.None;
            log.BackColor = background;
            log.ForeColor = Color.Gray;
            log.Font = new Font("Consolas", 9f);
            log.Dock = DockStyle.Fill;
            log.Margin = new Padding(3, 14, 3, 14);

            Button openLogs = new Button();
            openLogs.Text = Program.T("打开日志文件夹", "Open the log folder");
            openLogs.Click += delegate { MainForm.OpenLogs(); };
            retry.Text = Program.T("重新启动", "Start again");
            retry.Click += delegate { if (RetryRequested != null) RetryRequested(); };
            buttons.AutoSize = true;
            buttons.Anchor = AnchorStyles.None;
            foreach (Button button in new[] { retry, openLogs })
            {
                button.AutoSize = true;
                button.Padding = new Padding(10, 4, 10, 4);
                button.FlatStyle = FlatStyle.System;
                button.ForeColor = foreground;
                buttons.Controls.Add(button);
            }

            TableLayoutPanel table = new TableLayoutPanel();
            table.Dock = DockStyle.Fill;
            table.ColumnCount = 1;
            table.RowCount = 5;
            table.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100f));
            table.RowStyles.Add(new RowStyle(SizeType.Percent, 42f));
            table.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            table.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            table.RowStyles.Add(new RowStyle(SizeType.Percent, 58f));
            table.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            table.Controls.Add(picture, 0, 0);
            table.Controls.Add(status, 0, 1);
            table.Controls.Add(progress, 0, 2);
            table.Controls.Add(log, 0, 3);
            table.Controls.Add(buttons, 0, 4);
            Controls.Add(table);
            clock.Interval = 250;
            clock.Tick += delegate { elapsed += clock.Interval; Reveal(); };
        }

        private void Reveal()
        {
            if (!Visible) clock.Stop();
            status.Visible = progress.Visible = elapsed >= TextAfter;
            log.Visible = buttons.Visible = elapsed >= LogAfter;
        }

        internal void Begin()
        {
            retry.Visible = false;
            elapsed = 0;
            Reveal();
            clock.Start();
            SetStatus(Program.T("正在启动…", "Starting…"));
        }

        internal void SetStatus(string text)
        {
            status.Text = text;
        }

        internal void Finish(string text, bool canRetry)
        {
            clock.Stop();
            elapsed = LogAfter;
            Reveal();
            progress.Visible = false;
            retry.Visible = canRetry;
            SetStatus(text);
        }

        internal void AddLine(string text)
        {
            if (!Visible) return;
            if (++lines > KeptLines)
            {
                log.Clear();
                lines = 1;
            }
            log.AppendText(text + Environment.NewLine);
        }

        protected override void Dispose(bool disposing)
        {
            if (disposing) clock.Dispose();
            base.Dispose(disposing);
        }
    }

    internal enum CloseChoice
    {
        Cancel,
        Background,
        Stop,
    }

    internal static class CloseDialog
    {
        internal static CloseChoice Ask(Form owner, bool preparing, bool explicitQuit)
        {
            CloseChoice choice = CloseChoice.Cancel;
            using (Form dialog = new Form())
            {
                dialog.Text = "ASMR Dubber";
                dialog.Font = owner.Font;
                dialog.AutoScaleDimensions = new SizeF(96f, 96f);
                dialog.AutoScaleMode = AutoScaleMode.Dpi;
                dialog.FormBorderStyle = FormBorderStyle.FixedDialog;
                dialog.StartPosition = FormStartPosition.CenterParent;
                dialog.MaximizeBox = false;
                dialog.MinimizeBox = false;
                dialog.ShowInTaskbar = false;
                dialog.ClientSize = new Size(500, 150);
                Label text = new Label();
                text.Location = new Point(22, 20);
                text.Size = new Size(456, 66);
                text.Text = preparing
                    ? Program.T(
                        "正在准备运行环境。现在退出会中断，下次启动会继续。",
                        "The runtime is still being prepared. Quitting interrupts it; the next start continues.")
                    : Program.T(
                        "还有任务在运行。放到后台会继续做完；停止的话，已完成的部分会保留，下次可以接着做。",
                        "Tasks are still running. They finish in the background, or stop now and continue later; finished parts are kept.");
                dialog.Controls.Add(text);
                FlowLayoutPanel buttons = new FlowLayoutPanel();
                buttons.FlowDirection = FlowDirection.RightToLeft;
                buttons.Location = new Point(12, 98);
                buttons.Size = new Size(476, 42);
                Button cancel = AddButton(buttons, Program.T("取消", "Cancel"), delegate { dialog.Close(); });
                Button stop = AddButton(buttons, Program.T("停止并退出", "Stop and quit"), delegate
                {
                    choice = CloseChoice.Stop;
                    dialog.Close();
                });
                Button background = AddButton(buttons, Program.T("放到后台继续", "Keep running"), delegate
                {
                    choice = CloseChoice.Background;
                    dialog.Close();
                });
                dialog.Controls.Add(buttons);
                dialog.CancelButton = cancel;
                dialog.AcceptButton = explicitQuit ? stop : background;
                dialog.ActiveControl = explicitQuit ? stop : background;
                dialog.ShowDialog(owner);
            }
            return choice;
        }

        private static Button AddButton(Control parent, string text, EventHandler clicked)
        {
            Button button = new Button();
            button.Text = text;
            button.AutoSize = true;
            button.Padding = new Padding(8, 3, 8, 3);
            button.Click += clicked;
            parent.Controls.Add(button);
            return button;
        }
    }

    // Remembers where the window was, and ignores places that no longer exist.
    internal static class WindowMemory
    {
        private static string FilePath
        {
            get { return Path.Combine(Program.Root, ".asmr-dubber", "runtime", "window.txt"); }
        }

        internal static void Restore(Form form)
        {
            try
            {
                string[] parts = File.ReadAllText(FilePath).Split(',');
                int[] numbers = Array.ConvertAll(parts, delegate(string part)
                {
                    return int.Parse(part, CultureInfo.InvariantCulture);
                });
                if (numbers.Length != 5) return;
                Rectangle bounds = new Rectangle(numbers[0], numbers[1], numbers[2], numbers[3]);
                Rectangle visible = Rectangle.Intersect(Screen.FromRectangle(bounds).WorkingArea, bounds);
                if (visible.Width < 200 || visible.Height < 150) return;
                form.StartPosition = FormStartPosition.Manual;
                form.Bounds = bounds;
                if (numbers[4] == 1) form.WindowState = FormWindowState.Maximized;
            }
            catch (IOException)
            {
                // First start.
            }
            catch (FormatException)
            {
                // A damaged file only costs the remembered position.
            }
        }

        internal static void Save(Form form)
        {
            Rectangle bounds = form.WindowState == FormWindowState.Normal ? form.Bounds : form.RestoreBounds;
            int maximized = form.WindowState == FormWindowState.Maximized ? 1 : 0;
            try
            {
                Directory.CreateDirectory(Path.GetDirectoryName(FilePath));
                File.WriteAllText(FilePath, string.Format(
                    CultureInfo.InvariantCulture, "{0},{1},{2},{3},{4}",
                    bounds.X, bounds.Y, bounds.Width, bounds.Height, maximized));
            }
            catch (IOException exception)
            {
                Backend.Log("Window position not saved: " + exception.Message);
            }
        }
    }
}
