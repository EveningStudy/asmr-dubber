using System;
using System.Diagnostics;
using System.IO;
using System.Net;
using System.Net.NetworkInformation;
using System.Net.Sockets;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;

namespace ASMRDubberLauncher
{
    // Prepares, starts, watches and stops the local Python service. No user interface here.
    internal sealed partial class Backend : IDisposable
    {
        private const string ProductMarker = "asmr-dubber-product-marker";
        private static readonly object LogLock = new object();
        private static string logFile;

        private readonly string root;
        private readonly string attachUrl;
        private Process activeProcess;
        private volatile bool stopping;
        private bool ownsPortFile;

        internal event Action<string> Status;
        internal event Action<string> Output;
        internal event Action<string> Ready;
        internal event Action<string> Stopped;

        internal string Url { get; private set; }
        internal bool Owned { get; private set; }
        internal bool Preparing { get; private set; }

        internal Backend(string root, string attachUrl)
        {
            this.root = root;
            this.attachUrl = attachUrl == null ? null : attachUrl.TrimEnd('/');
            Url = "";
            logFile = Path.Combine(root, ".asmr-dubber", "logs", "launcher.log");
            InitializeChildProcessJob();
        }

        internal static string LogDirectory
        {
            get { return Path.GetDirectoryName(logFile); }
        }

        internal void Start()
        {
            Thread worker = new Thread(delegate()
            {
                try
                {
                    Run();
                }
                catch (Exception exception)
                {
                    if (stopping) return;
                    Log(exception.ToString());
                    Raise(Stopped, exception.Message);
                }
            });
            worker.IsBackground = true;
            worker.Start();
        }

        private void Run()
        {
            Owned = false;
            if (attachUrl != null)
            {
                Url = attachUrl;
                Raise(Ready, Url);
                return;
            }
            RotateLog();
            if (!File.Exists(Path.Combine(root, "scripts", "windows", "run-ui.ps1")))
            {
                throw new FileNotFoundException(Program.T(
                    "项目文件不完整。请保持 ASMR-Dubber.exe 位于项目根目录，并重新下载 scripts 目录。",
                    "Program files are missing. Keep ASMR-Dubber.exe in the program folder and download the scripts folder again."));
            }
            string running = UrlForPort(ReadSavedPort(root));
            if (BelongsTo(running, root))
            {
                Url = running;
                Raise(Ready, Url);
                return;
            }
            // The thorough check costs several seconds; it is only needed when the files changed
            // since the last successful start, or when that start fails.
            bool verified = ReadText(StampFile) == Fingerprint();
            if (!verified) PrepareEnvironment();
            if (Serve(verified) || stopping) return;
            DeleteQuietly(SnapshotFile);
            PrepareEnvironment();
            Serve(false);
        }

        private void PrepareEnvironment()
        {
            Preparing = true;
            try
            {
                Raise(Status, Program.T("正在检查运行环境…", "Checking the runtime…"));
                try
                {
                    RepairPortablePaths();
                }
                catch (Exception exception)
                {
                    // A damaged environment is rebuilt below.
                    Log("Repair failed: " + exception.Message);
                }
                if (IsInstalled()) return;
                Raise(Status, Program.T(
                    "第一次启动，正在准备基础运行环境。模型稍后可在界面里下载。",
                    "First start: preparing the basic runtime. Models can be downloaded later in the app."));
                int code = RunScript("setup.ps1", "-Profile Core");
                if (stopping) return;
                if (code != 0)
                {
                    throw new InvalidOperationException(Program.T(
                        "基础环境准备失败，请查看下方日志。",
                        "Preparing the runtime failed. See the log below."));
                }
                RepairPortablePaths();
            }
            finally
            {
                Preparing = false;
            }
        }

        // Returns false when the service ended before it was ready and a full check may help.
        private bool Serve(bool mayRetry)
        {
            if (stopping) return true;
            int port = FindAvailablePort(7860, 100);
            Url = UrlForPort(port);
            SavePort(port);
            ownsPortFile = true;
            Raise(Status, Program.T("正在启动…", "Starting…"));
            Process process = (mayRetry ? StartService(port) : null)
                ?? StartScript("run-ui.ps1", "-HostAddress \"127.0.0.1\" -Port " + port);
            activeProcess = process;
            Owned = true;
            DateTime slow = DateTime.UtcNow.AddSeconds(90);
            bool ready = false;
            while (!process.HasExited)
            {
                if (Responds(Url))
                {
                    ready = true;
                    WriteStamp();
                    Raise(Ready, Url);
                    process.WaitForExit();
                    break;
                }
                if (DateTime.UtcNow > slow)
                {
                    Raise(Status, Program.T(
                        "启动比平时久，请查看下方日志。",
                        "This takes longer than usual. See the log below."));
                    slow = DateTime.MaxValue;
                }
                Thread.Sleep(40);
            }
            int code = process.ExitCode;
            activeProcess = null;
            Owned = false;
            if (stopping) return true;
            Log("Service ended with exit code " + code);
            if (!ready)
            {
                DeleteQuietly(StampFile);
                if (mayRetry) return false;
            }
            Raise(Stopped, Program.T(
                "后台服务停止了（退出码 " + code + "）。已完成的结果都保留着。",
                "The background service stopped (exit code " + code + "). Finished results are kept."));
            return true;
        }

        private static void Raise(Action<string> handler, string value)
        {
            if (handler != null) handler(value);
        }

        internal bool IsInstalled()
        {
            string scripts = Path.Combine(root, ".asmr-dubber", "venv", "Scripts");
            string python = Path.Combine(scripts, "python.exe");
            if (!File.Exists(python) || !File.Exists(Path.Combine(scripts, "asmr-dubber.exe")))
            {
                return false;
            }
            try
            {
                ProcessStartInfo info = new ProcessStartInfo();
                info.FileName = python;
                info.Arguments = "-c \"import asmr_dubber.http_server, av, soundfile; from asmr_dubber.edge_tts_client import require_compatible_client; require_compatible_client()\"";
                info.WorkingDirectory = root;
                info.UseShellExecute = false;
                info.CreateNoWindow = true;
                using (Process check = Process.Start(info))
                {
                    if (check == null || !check.WaitForExit(30000))
                    {
                        if (check != null) check.Kill();
                        return false;
                    }
                    return check.ExitCode == 0;
                }
            }
            catch (Exception exception)
            {
                Log("Runtime check failed: " + exception.Message);
                return false;
            }
        }

        private void RepairPortablePaths()
        {
            string python = Path.Combine(root, ".asmr-dubber", "venv", "Scripts", "python.exe");
            if (!File.Exists(python)) return;
            if (RunScript("run-cli.ps1", "--help") != 0)
            {
                throw new InvalidOperationException(Program.T(
                    "项目内部可移动路径修复失败，请查看日志后重新启动。",
                    "Repairing the portable paths failed. See the log and start again."));
            }
        }

        private int RunScript(string script, string arguments)
        {
            Process process = StartScript(script, arguments);
            activeProcess = process;
            process.WaitForExit();
            activeProcess = null;
            return process.ExitCode;
        }

        // Asks the service to finish cleanly, then makes sure that nothing is left behind.
        internal void Stop(int milliseconds)
        {
            stopping = true;
            Process process = activeProcess;
            if (!string.IsNullOrEmpty(Url) && Responds(Url)) RequestShutdown();
            try
            {
                if (process != null && !process.WaitForExit(milliseconds)) StopProcessTree(process);
            }
            catch (InvalidOperationException)
            {
                // The process ended between the checks.
            }
        }

        private void RequestShutdown()
        {
            try
            {
                Match token = Regex.Match(
                    Fetch(Url + "/"), "name=\"asmr-session\" content=\"([^\"]+)\"");
                if (!token.Success) return;
                HttpWebRequest request = (HttpWebRequest)WebRequest.Create(Url + "/api/app/shutdown");
                request.Method = "POST";
                request.Proxy = null;
                request.Timeout = 5000;
                request.ContentType = "application/json";
                request.Headers["X-ASMR-Token"] = token.Groups[1].Value;
                using (Stream body = request.GetRequestStream()) body.Write(new byte[] { 123, 125 }, 0, 2);
                using (request.GetResponse()) { }
            }
            catch (WebException exception)
            {
                Log("Shutdown request failed: " + exception.Message);
            }
        }

        public void Dispose()
        {
            stopping = true;
            StopProcessTree(activeProcess);
            if (ownsPortFile) DeleteQuietly(PortFile(root));
            CloseChildProcessJob();
        }

        private static string Fetch(string url)
        {
            HttpWebRequest request = (HttpWebRequest)WebRequest.Create(url);
            request.Proxy = null;
            request.Timeout = 1000;
            request.ReadWriteTimeout = 1000;
            using (WebResponse response = request.GetResponse())
            using (StreamReader reader = new StreamReader(response.GetResponseStream(), Encoding.UTF8, true))
            {
                return reader.ReadToEnd();
            }
        }

        internal static bool Responds(string url)
        {
            // Connecting to a port without a listener costs Windows up to a second.
            int port = new Uri(url).Port;
            if (!Array.Exists(
                IPGlobalProperties.GetIPGlobalProperties().GetActiveTcpListeners(),
                delegate(IPEndPoint listener) { return listener.Port == port; })) return false;
            try
            {
                return Fetch(url + "/").IndexOf(ProductMarker, StringComparison.Ordinal) >= 0;
            }
            catch (WebException)
            {
                return false;
            }
            catch (IOException)
            {
                return false;
            }
        }

        // Another copy of the program, such as the previous version, may own the same port.
        private static bool BelongsTo(string url, string root)
        {
            if (!Responds(url)) return false;
            try
            {
                Match program = Regex.Match(Fetch(url + "/"), "name=\"asmr-program\" content=\"([^\"]+)\"");
                return program.Success && string.Equals(
                    Uri.UnescapeDataString(program.Groups[1].Value).TrimEnd('\\'),
                    root.TrimEnd('\\'), StringComparison.OrdinalIgnoreCase);
            }
            catch (WebException)
            {
                return false;
            }
        }

        private string StampFile
        {
            get { return Path.Combine(root, ".asmr-dubber", "runtime", "launcher-verified.txt"); }
        }

        // Written by run-cli.ps1: the environment it prepared for Python.
        private string SnapshotFile
        {
            get { return Path.Combine(root, ".asmr-dubber", "runtime", "launch-environment.txt"); }
        }

        private string Fingerprint()
        {
            StringBuilder parts = new StringBuilder(root.ToUpperInvariant());
            parts.Append('|').Append(Environment.GetEnvironmentVariable("HF_ENDPOINT"));
            parts.Append('|').Append(Environment.GetEnvironmentVariable("ASMR_DUBBER_HF_ENDPOINT"));
            foreach (string name in new[]
            {
                "src\\asmr_dubber\\__init__.py", "uv.lock", "mirrors.json", "scripts\\mirrors.ps1",
                "scripts\\portable-runtime.ps1", "scripts\\windows-runtime.ps1",
                "scripts\\windows\\run-cli.ps1", ".asmr-dubber\\venv\\pyvenv.cfg",
            })
            {
                FileInfo file = new FileInfo(Path.Combine(root, name));
                parts.Append('|').Append(file.Exists ? file.Length + ":" + file.LastWriteTimeUtc.Ticks : "missing");
            }
            using (SHA256 algorithm = SHA256.Create())
            {
                return BitConverter.ToString(algorithm.ComputeHash(Encoding.UTF8.GetBytes(parts.ToString())));
            }
        }

        private static string ReadText(string path)
        {
            try
            {
                return File.ReadAllText(path);
            }
            catch (IOException)
            {
                return "";
            }
        }

        private void WriteStamp()
        {
            Directory.CreateDirectory(Path.GetDirectoryName(StampFile));
            File.WriteAllText(StampFile, Fingerprint());
        }

        internal static string UrlForPort(int port)
        {
            return "http://127.0.0.1:" + port;
        }

        private static string PortFile(string root)
        {
            return Path.Combine(root, ".asmr-dubber", "runtime", "ui-port.txt");
        }

        internal static int ReadSavedPort(string root)
        {
            try
            {
                int port;
                if (int.TryParse(File.ReadAllText(PortFile(root)).Trim(), out port)
                    && port > 0 && port <= 65535)
                {
                    return port;
                }
            }
            catch (IOException)
            {
                // The first launch has no port marker yet.
            }
            return 7860;
        }

        private void SavePort(int port)
        {
            Directory.CreateDirectory(Path.GetDirectoryName(PortFile(root)));
            File.WriteAllText(PortFile(root), port.ToString(), new UTF8Encoding(false));
        }

        private static void DeleteQuietly(string path)
        {
            try
            {
                File.Delete(path);
            }
            catch (IOException)
            {
                // A stale marker is harmless because every use verifies it.
            }
        }

        private static int FindAvailablePort(int first, int count)
        {
            for (int port = first; port < first + count; port++)
            {
                TcpListener listener = new TcpListener(IPAddress.Loopback, port);
                try
                {
                    listener.Start();
                    return port;
                }
                catch (SocketException)
                {
                    // Try the next port.
                }
                finally
                {
                    listener.Stop();
                }
            }
            throw new InvalidOperationException(Program.T(
                "找不到可用的本机网页端口（7860–7959）。", "No free local port was found (7860–7959)."));
        }
    }
}
