using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Runtime.CompilerServices;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

namespace ASMRDubberLauncher
{
    // Shows the local interface with the WebView2 runtime that ships with Windows.
    internal sealed class WebPane : Panel
    {
        // A page in a minimised or hidden window must keep following its tasks.
        private const string BrowserArguments =
            "--disable-background-timer-throttling --disable-renderer-backgrounding "
            + "--disable-backgrounding-occluded-windows";

        private readonly string dataFolder;
        private WebView2 view;
        private string address;
        private string failure;
        private bool ready;
        private int crashes;

        internal event Action Shown;
        internal event Action<Dictionary<string, object>> Message;
        internal event Action<string> Failed;

        internal WebPane(string dataFolder)
        {
            this.dataFolder = dataFolder;
        }

        [MethodImpl(MethodImplOptions.NoInlining)]
        internal static string RuntimeVersion()
        {
            CoreWebView2Environment.SetLoaderDllFolderPath(WebViewLibraries.Folder);
            return CoreWebView2Environment.GetAvailableBrowserVersionString() ?? "";
        }

        // Started together with the service, so the page can open as soon as the service answers.
        internal async void Prepare()
        {
            if (view != null) return;
            failure = null;
            try
            {
                WebView2 created = new WebView2();
                created.Dock = DockStyle.Fill;
                created.DefaultBackgroundColor = BackColor;
                Controls.Add(created);
                view = created;
                CoreWebView2EnvironmentOptions options =
                    new CoreWebView2EnvironmentOptions(BrowserArguments);
                CoreWebView2Environment environment = await CoreWebView2Environment.CreateAsync(
                    null, dataFolder, options);
                await created.EnsureCoreWebView2Async(environment);
                Configure(created.CoreWebView2);
                ready = true;
                if (address != null) created.CoreWebView2.Navigate(address);
            }
            catch (Exception exception)
            {
                Backend.Log("WebView2 failed: " + exception);
                failure = exception.Message;
                if (address != null && Failed != null) Failed(failure);
            }
        }

        internal void Open(string url)
        {
            address = url;
            if (ready) view.CoreWebView2.Navigate(address);
            else if (failure != null && Failed != null) Failed(failure);
            else Prepare();
        }

        internal void FocusPage()
        {
            if (view != null && view.CoreWebView2 != null) view.Focus();
        }

        private void Configure(CoreWebView2 core)
        {
            core.Settings.IsStatusBarEnabled = false;
            core.Settings.IsPasswordAutosaveEnabled = false;
            core.Settings.IsGeneralAutofillEnabled = false;
            core.NavigationStarting += delegate(object sender, CoreWebView2NavigationStartingEventArgs e)
            {
                if (IsOwnPage(e.Uri)) return;
                e.Cancel = true;
                OpenLink(e.Uri);
            };
            core.NewWindowRequested += delegate(object sender, CoreWebView2NewWindowRequestedEventArgs e)
            {
                e.Handled = true;
                OpenLink(e.Uri);
            };
            core.NavigationCompleted += delegate(object sender, CoreWebView2NavigationCompletedEventArgs e)
            {
                if (e.IsSuccess && Shown != null) Shown();
            };
            core.WebMessageReceived += delegate(object sender, CoreWebView2WebMessageReceivedEventArgs e)
            {
                if (!IsOwnPage(e.Source)) return;
                Dictionary<string, object> message = Parse(e.TryGetWebMessageAsString());
                if (message == null) return;
                object value;
                string type = message.TryGetValue("type", out value) ? value as string : null;
                if (type == "drop") AnswerDrop(core, e.AdditionalObjects);
                else if (Message != null) Message(message);
            };
            core.ProcessFailed += delegate(object sender, CoreWebView2ProcessFailedEventArgs e)
            {
                Backend.Log("WebView2 process: " + e.ProcessFailedKind);
                if (e.ProcessFailedKind == CoreWebView2ProcessFailedKind.BrowserProcessExited)
                {
                    BeginInvoke(new Action(Recreate));
                }
                else if (e.ProcessFailedKind == CoreWebView2ProcessFailedKind.RenderProcessExited)
                {
                    // The page returns to the project and step it showed before.
                    BeginInvoke(new Action(delegate { view.CoreWebView2.Navigate(address); }));
                }
            };
        }

        // A page never sees where dropped files are; with their paths nothing has to be copied.
        private static void AnswerDrop(CoreWebView2 core, IReadOnlyList<object> dropped)
        {
            List<string> files = new List<string>();
            List<string> folders = new List<string>();
            foreach (object item in dropped ?? new object[0])
            {
                CoreWebView2File file = item as CoreWebView2File;
                if (file == null) continue;
                if (Directory.Exists(file.Path)) folders.Add(file.Path);
                else files.Add(file.Path);
            }
            Dictionary<string, object> answer = new Dictionary<string, object>();
            answer["files"] = files;
            answer["folders"] = folders;
            core.PostWebMessageAsString(new JavaScriptSerializer().Serialize(answer));
        }

        private void Recreate()
        {
            crashes++;
            Controls.Remove(view);
            view.Dispose();
            view = null;
            ready = false;
            if (crashes > 3)
            {
                if (Failed != null) Failed("WebView2");
                return;
            }
            Open(address);
        }

        private bool IsOwnPage(string uri)
        {
            return uri != null && address != null && (uri + "/").StartsWith(address + "/", StringComparison.OrdinalIgnoreCase);
        }

        private static void OpenLink(string uri)
        {
            Uri parsed;
            if (Uri.TryCreate(uri, UriKind.Absolute, out parsed)
                && (parsed.Scheme == Uri.UriSchemeHttp || parsed.Scheme == Uri.UriSchemeHttps))
            {
                Program.OpenExternal(parsed.AbsoluteUri);
            }
        }

        private static Dictionary<string, object> Parse(string text)
        {
            try
            {
                return new JavaScriptSerializer().Deserialize<Dictionary<string, object>>(text);
            }
            catch (ArgumentException)
            {
                return null;
            }
            catch (InvalidOperationException)
            {
                return null;
            }
        }
    }
}
