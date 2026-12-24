using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Runtime.Versioning;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Windows.Forms;

[assembly: AssemblyTitle("ASMR Dubber")]
[assembly: AssemblyDescription("ASMR Dubber")]
[assembly: AssemblyCompany("ASMR Dubber contributors")]
[assembly: AssemblyProduct("ASMR Dubber")]
[assembly: AssemblyCopyright("Copyright (c) ASMR Dubber contributors")]
[assembly: AssemblyVersion("3.1.0.0")]
[assembly: AssemblyFileVersion("3.1.0.0")]
[assembly: TargetFramework(".NETFramework,Version=v4.6.2")]

namespace ASMRDubberLauncher
{
    // Entry point: one instance per program folder, everything else lives in the window.
    internal static class Program
    {
        internal static string Root;

        [STAThread]
        private static int Main(string[] args)
        {
            Root = Path.GetFullPath(AppDomain.CurrentDomain.BaseDirectory);
            if (args.Length == 2 && args[0] == "--self-test")
            {
                WriteSelfTest(args[1]);
                return 0;
            }
            // Development aid: show the window for a server that is already running.
            string attachUrl = args.Length == 2 && args[0] == "--attach" ? args[1] : null;
            string identity = PathHash(Root) + (attachUrl == null ? "" : "-attach");
            string mutexName = "Local\\ASMRDubberPortableLauncher-" + identity;
            string showName = "Local\\ASMRDubberPortableLauncherShow-" + identity;

            WebViewLibraries.Register(Root);
            AppDomain.CurrentDomain.UnhandledException += delegate(object sender, UnhandledExceptionEventArgs e)
            {
                Backend.Log("Unhandled: " + e.ExceptionObject);
            };
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            bool restart;
            bool created;
            using (Mutex mutex = new Mutex(true, mutexName, out created))
            {
                if (!created)
                {
                    ShowRunningInstance(showName);
                    return 0;
                }
                using (EventWaitHandle show = new EventWaitHandle(
                    false, EventResetMode.AutoReset, showName))
                using (Backend backend = new Backend(Root, attachUrl))
                using (MainForm window = new MainForm(backend, show))
                {
                    Application.Run(window);
                    restart = window.RestartRequested;
                }
            }
            if (restart)
            {
                Process.Start(Application.ExecutablePath);
            }
            return 0;
        }

        private static void ShowRunningInstance(string showName)
        {
            NativeShell.AllowSetForegroundWindow(NativeShell.AnyProcess);
            for (int attempt = 0; attempt < 10; attempt++)
            {
                EventWaitHandle show;
                if (EventWaitHandle.TryOpenExisting(showName, out show))
                {
                    using (show) show.Set();
                    return;
                }
                Thread.Sleep(100);
            }
            // The running copy is the console launcher of 3.0 and earlier.
            MessageBox.Show(
                T("旧版本还在运行。请先关掉它的黑色窗口，再打开 ASMR-Dubber.exe。",
                    "The previous version is still running. Close its black console window, then open ASMR-Dubber.exe again."),
                "ASMR Dubber", MessageBoxButtons.OK, MessageBoxIcon.Information);
        }

        internal static void OpenExternal(string target)
        {
            try
            {
                Process.Start(target);
            }
            catch (Exception exception)
            {
                Backend.Log("Could not open " + target + ": " + exception.Message);
            }
        }

        // The interface preferences are written by the program itself (interface.json).
        private static string Preference(string pattern)
        {
            try
            {
                string text = File.ReadAllText(
                    Path.Combine(Root, ".asmr-dubber", "config", "interface.json"));
                Match match = Regex.Match(text, pattern);
                return match.Success ? match.Groups[1].Value : "";
            }
            catch (IOException)
            {
                return "";
            }
            catch (UnauthorizedAccessException)
            {
                return "";
            }
        }

        internal static bool English
        {
            get { return Preference("\"ui_language\"\\s*:\\s*\"(\\w+)\"") == "en"; }
        }

        internal static bool BrowserMode
        {
            get { return Preference("\"ui_mode\"\\s*:\\s*\"(\\w+)\"") == "browser"; }
        }

        internal static string Theme
        {
            get { return Preference("\"ui_theme\"\\s*:\\s*\"(\\w+)\""); }
        }

        internal static bool OpensBrowser
        {
            get { return Preference("\"open_browser\"\\s*:\\s*(\\w+)") != "false"; }
        }

        internal static string T(string chinese, string english)
        {
            return English ? english : chinese;
        }

        internal static string PathHash(string value)
        {
            string normalized = value.TrimEnd(Path.DirectorySeparatorChar).ToUpperInvariant();
            using (SHA256 algorithm = SHA256.Create())
            {
                byte[] digest = algorithm.ComputeHash(Encoding.UTF8.GetBytes(normalized));
                StringBuilder result = new StringBuilder(16);
                for (int index = 0; index < 8; index++)
                {
                    result.Append(digest[index].ToString("x2"));
                }
                return result.ToString();
            }
        }

        private static void WriteSelfTest(string destination)
        {
            WebViewLibraries.Register(Root);
            string result = string.Join(
                Environment.NewLine,
                new[]
                {
                    "root=" + Root,
                    "run=" + File.Exists(Path.Combine(Root, "scripts", "windows", "run-ui.ps1")),
                    "frontend=" + File.Exists(
                        Path.Combine(Root, "src", "asmr_dubber", "frontend", "index.html")),
                    "installed=" + new Backend(Root, null).IsInstalled(),
                    "powershell=" + (Backend.FindPowerShell() ?? ""),
                    "webview=" + WebViewLibraries.RuntimeVersion(),
                });
            File.WriteAllText(destination, result, new UTF8Encoding(false));
        }
    }
}
