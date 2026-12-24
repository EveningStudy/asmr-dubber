using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Windows.Forms;
using Microsoft.Win32;

namespace ASMRDubberLauncher
{
    // The WebView2 files live next to the launcher source instead of cluttering the root folder.
    internal static class WebViewLibraries
    {
        private static readonly Dictionary<string, Assembly> Loaded = new Dictionary<string, Assembly>();
        private static string folder;

        internal static void Register(string root)
        {
            if (folder != null) return;
            folder = Path.Combine(root, "launcher", "windows", "webview2");
            AppDomain.CurrentDomain.AssemblyResolve += Resolve;
        }

        internal static string Folder
        {
            get { return folder; }
        }

        private static Assembly Resolve(object sender, ResolveEventArgs arguments)
        {
            string name = new AssemblyName(arguments.Name).Name;
            Assembly assembly;
            if (Loaded.TryGetValue(name, out assembly)) return assembly;
            string file = Path.Combine(folder, name + ".dll");
            if (!name.StartsWith("Microsoft.Web.WebView2.", StringComparison.Ordinal) || !File.Exists(file))
            {
                return null;
            }
            // Loaded from memory: Windows marks files from a downloaded ZIP as coming from the
            // internet and .NET refuses to load such files, and an update must be able to
            // replace them while the program runs.
            assembly = Assembly.Load(File.ReadAllBytes(file));
            Loaded[name] = assembly;
            return assembly;
        }

        // Empty when Windows has no WebView2 runtime; the browser is used then.
        internal static string RuntimeVersion()
        {
            try
            {
                return WebPane.RuntimeVersion();
            }
            catch (Exception exception)
            {
                Backend.Log("WebView2 is not available: " + exception.Message);
                return "";
            }
        }
    }

    internal static class NativeShell
    {
        internal const int AnyProcess = -1;
        internal const int DpiChanged = 0x02E0;
        private const int DarkTitleBar = 20;
        private const int CaptionColor = 35;

        internal enum Progress
        {
            None = 0,
            Unknown = 1,
            Normal = 2,
        }

        internal static bool DarkTheme
        {
            get
            {
                string chosen = Program.Theme;
                if (chosen == "dark" || chosen == "light") return chosen == "dark";
                object value = Registry.GetValue(
                    "HKEY_CURRENT_USER\\Software\\Microsoft\\Windows\\CurrentVersion\\Themes\\Personalize",
                    "AppsUseLightTheme", 1);
                return value is int && (int)value == 0;
            }
        }

        // The same colours as --base in the page's styles.css.
        internal static Color WindowColor(bool dark)
        {
            return dark ? Color.FromArgb(28, 26, 27) : Color.FromArgb(242, 240, 239);
        }

        internal static void ApplyTitleBar(Form form, bool darkTheme)
        {
            int dark = darkTheme ? 1 : 0;
            DwmSetWindowAttribute(form.Handle, DarkTitleBar, ref dark, sizeof(int));
            // Windows 10 ignores the caption colour.
            int color = ColorTranslator.ToWin32(WindowColor(darkTheme));
            DwmSetWindowAttribute(form.Handle, CaptionColor, ref color, sizeof(int));
        }

        internal static void ResizeForDpi(Form form, ref Message message)
        {
            Rect area = (Rect)Marshal.PtrToStructure(message.LParam, typeof(Rect));
            form.Bounds = Rectangle.FromLTRB(area.Left, area.Top, area.Right, area.Bottom);
        }

        internal static void ShowProgress(Form form, Progress state, int percent)
        {
            if (!form.IsHandleCreated) return;
            try
            {
                if (taskbar == null)
                {
                    taskbar = (ITaskbarList3)new TaskbarList();
                    taskbar.HrInit();
                }
                taskbar.SetProgressState(form.Handle, (int)state);
                if (state == Progress.Normal)
                {
                    taskbar.SetProgressValue(form.Handle, (ulong)percent, 100);
                }
            }
            catch (COMException exception)
            {
                Backend.Log("Taskbar progress: " + exception.Message);
            }
        }

        internal static void Flash(Form form)
        {
            FlashInformation information = new FlashInformation();
            information.Size = (uint)Marshal.SizeOf(information);
            information.Window = form.Handle;
            information.Flags = 2 | 12; // taskbar button, until the window comes to the front
            information.Count = 3;
            FlashWindowEx(ref information);
        }

        private static ITaskbarList3 taskbar;

        [ComImport]
        [Guid("56FDF344-FD6D-11d0-958A-006097C9A090")]
        private class TaskbarList
        {
        }

        [ComImport]
        [Guid("EA1AFB91-9E28-4B86-90E9-9E9F8A5EEFAF")]
        [InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
        private interface ITaskbarList3
        {
            void HrInit();
            void AddTab(IntPtr window);
            void DeleteTab(IntPtr window);
            void ActivateTab(IntPtr window);
            void SetActiveAlt(IntPtr window);
            void MarkFullscreenWindow(IntPtr window, [MarshalAs(UnmanagedType.Bool)] bool fullscreen);
            void SetProgressValue(IntPtr window, ulong completed, ulong total);
            void SetProgressState(IntPtr window, int state);
        }

        [StructLayout(LayoutKind.Sequential)]
        private struct Rect
        {
            internal int Left;
            internal int Top;
            internal int Right;
            internal int Bottom;
        }

        [StructLayout(LayoutKind.Sequential)]
        private struct FlashInformation
        {
            internal uint Size;
            internal IntPtr Window;
            internal uint Flags;
            internal uint Count;
            internal uint Timeout;
        }

        [DllImport("user32.dll")]
        [return: MarshalAs(UnmanagedType.Bool)]
        internal static extern bool AllowSetForegroundWindow(int process);

        [DllImport("user32.dll")]
        [return: MarshalAs(UnmanagedType.Bool)]
        internal static extern bool SetForegroundWindow(IntPtr window);

        [DllImport("user32.dll")]
        internal static extern IntPtr GetForegroundWindow();

        [DllImport("user32.dll")]
        [return: MarshalAs(UnmanagedType.Bool)]
        private static extern bool FlashWindowEx(ref FlashInformation information);

        [DllImport("dwmapi.dll")]
        private static extern int DwmSetWindowAttribute(IntPtr window, int attribute, ref int value, int size);
    }
}
