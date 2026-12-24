using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;

namespace ASMRDubberLauncher
{
    // Child processes: hidden PowerShell scripts, their output, and a job that ends with us.
    internal sealed partial class Backend
    {
        private const long LogLimit = 2 * 1024 * 1024;
        private IntPtr jobHandle;

        private void InitializeChildProcessJob()
        {
            jobHandle = NativeMethods.CreateJobObject(IntPtr.Zero, null);
            if (jobHandle == IntPtr.Zero) return;
            NativeMethods.JobObjectExtendedLimitInformation information =
                new NativeMethods.JobObjectExtendedLimitInformation();
            information.BasicLimitInformation.LimitFlags = NativeMethods.JobObjectLimitKillOnJobClose;
            int length = Marshal.SizeOf(information);
            IntPtr pointer = Marshal.AllocHGlobal(length);
            try
            {
                Marshal.StructureToPtr(information, pointer, false);
                if (!NativeMethods.SetInformationJobObject(
                    jobHandle,
                    NativeMethods.JobObjectInfoClass.ExtendedLimitInformation,
                    pointer,
                    (uint)length))
                {
                    CloseChildProcessJob();
                }
            }
            finally
            {
                Marshal.FreeHGlobal(pointer);
            }
        }

        private void CloseChildProcessJob()
        {
            if (jobHandle == IntPtr.Zero) return;
            NativeMethods.CloseHandle(jobHandle);
            jobHandle = IntPtr.Zero;
        }

        internal static string FindPowerShell()
        {
            string pwsh = Path.Combine(
                Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles),
                "PowerShell", "7", "pwsh.exe");
            if (File.Exists(pwsh)) return pwsh;
            string windowsPowerShell = Path.Combine(
                Environment.GetFolderPath(Environment.SpecialFolder.System),
                "WindowsPowerShell", "v1.0", "powershell.exe");
            return File.Exists(windowsPowerShell) ? windowsPowerShell : null;
        }

        private Process StartScript(string script, string extraArguments)
        {
            string powershell = FindPowerShell();
            if (powershell == null)
            {
                throw new FileNotFoundException(Program.T(
                    "找不到 PowerShell 7 或 Windows 自带的 PowerShell。",
                    "Neither PowerShell 7 nor Windows PowerShell was found."));
            }
            ProcessStartInfo info = new ProcessStartInfo();
            info.FileName = powershell;
            info.Arguments = "-NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File \""
                + Path.Combine(root, "scripts", "windows", script) + "\" " + extraArguments;
            info.EnvironmentVariables["ASMR_DUBBER_LAUNCH_SNAPSHOT"] = SnapshotFile;
            Log("> " + script + " " + extraArguments);
            return StartHidden(info);
        }

        // Null when the scripts have not recorded a usable environment yet.
        private Process StartService(int port)
        {
            string python = Path.Combine(root, ".asmr-dubber", "venv", "Scripts", "python.exe");
            string snapshot = ReadText(SnapshotFile);
            if (snapshot.Length == 0 || !File.Exists(python)) return null;
            ProcessStartInfo info = new ProcessStartInfo();
            info.FileName = python;
            info.Arguments = "-m asmr_dubber.cli ui --host 127.0.0.1 --port " + port;
            foreach (string line in snapshot.Split(new[] { '\r', '\n' }, StringSplitOptions.RemoveEmptyEntries))
            {
                int split = line.IndexOf('=');
                if (split < 1) return null;
                string name = line.Substring(0, split);
                string value = line.Substring(split + 1);
                if (name == "ASMR_DUBBER_FFMPEG" && !File.Exists(value)) return null;
                if (name[0] == '+')
                {
                    name = name.Substring(1);
                    value += info.EnvironmentVariables[name];
                }
                info.EnvironmentVariables[name] = value;
            }
            Log("> python " + info.Arguments);
            return StartHidden(info);
        }

        private Process StartHidden(ProcessStartInfo info)
        {
            info.WorkingDirectory = root;
            info.UseShellExecute = false;
            // One hidden console is shared by every child, so no window ever flashes up.
            info.CreateNoWindow = true;
            info.RedirectStandardOutput = true;
            info.RedirectStandardError = true;
            Process process = Process.Start(info);
            if (jobHandle != IntPtr.Zero)
            {
                NativeMethods.AssignProcessToJobObject(jobHandle, process.Handle);
            }
            ReadLines(process.StandardOutput.BaseStream);
            ReadLines(process.StandardError.BaseStream);
            return process;
        }

        private void ReadLines(Stream stream)
        {
            Thread reader = new Thread(delegate()
            {
                List<byte> line = new List<byte>();
                byte[] buffer = new byte[4096];
                try
                {
                    int count;
                    while ((count = stream.Read(buffer, 0, buffer.Length)) > 0)
                    {
                        for (int index = 0; index < count; index++)
                        {
                            // Progress bars redraw with a carriage return; each state is a line.
                            if (buffer[index] != 10 && buffer[index] != 13)
                            {
                                line.Add(buffer[index]);
                                continue;
                            }
                            Publish(line);
                        }
                    }
                    Publish(line);
                }
                catch (IOException)
                {
                    // The process was stopped while it was writing.
                }
                catch (ObjectDisposedException)
                {
                    // The process was stopped while it was writing.
                }
            });
            reader.IsBackground = true;
            reader.Start();
        }

        private void Publish(List<byte> line)
        {
            if (line.Count == 0) return;
            string text = Decode(line.ToArray());
            line.Clear();
            if (text.Trim().Length == 0) return;
            Log(text);
            Raise(Output, text);
        }

        // Our own programs write UTF-8, older Windows tools the local code page.
        private static string Decode(byte[] bytes)
        {
            try
            {
                return new UTF8Encoding(false, true).GetString(bytes);
            }
            catch (DecoderFallbackException)
            {
                return Encoding.Default.GetString(bytes);
            }
        }

        private static void RotateLog()
        {
            try
            {
                FileInfo file = new FileInfo(logFile);
                if (!file.Exists || file.Length < LogLimit) return;
                string older = logFile + ".old";
                File.Delete(older);
                file.MoveTo(older);
            }
            catch (IOException)
            {
                // Another program is reading the log; it is rotated next time.
            }
        }

        internal static void Log(string message)
        {
            try
            {
                lock (LogLock)
                {
                    Directory.CreateDirectory(LogDirectory);
                    File.AppendAllText(
                        logFile,
                        DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss ") + message + Environment.NewLine,
                        new UTF8Encoding(false));
                }
            }
            catch (IOException)
            {
                // Logging never stops the program.
            }
            catch (UnauthorizedAccessException)
            {
                // Logging never stops the program.
            }
        }

        private static void StopProcessTree(Process process)
        {
            if (process == null) return;
            try
            {
                if (process.HasExited) return;
                ProcessStartInfo info = new ProcessStartInfo();
                info.FileName = "taskkill.exe";
                info.Arguments = "/PID " + process.Id + " /T /F";
                info.UseShellExecute = false;
                info.CreateNoWindow = true;
                using (Process stop = Process.Start(info)) stop.WaitForExit(5000);
            }
            catch (Exception exception)
            {
                // The process may already have exited between the checks; the job ends the rest.
                Log("Stopping the service: " + exception.Message);
            }
        }

        private static class NativeMethods
        {
            internal const uint JobObjectLimitKillOnJobClose = 0x00002000;

            internal enum JobObjectInfoClass
            {
                ExtendedLimitInformation = 9,
            }

            [StructLayout(LayoutKind.Sequential)]
            internal struct IoCounters
            {
                internal ulong ReadOperationCount;
                internal ulong WriteOperationCount;
                internal ulong OtherOperationCount;
                internal ulong ReadTransferCount;
                internal ulong WriteTransferCount;
                internal ulong OtherTransferCount;
            }

            [StructLayout(LayoutKind.Sequential)]
            internal struct BasicLimitInformation
            {
                internal long PerProcessUserTimeLimit;
                internal long PerJobUserTimeLimit;
                internal uint LimitFlags;
                internal UIntPtr MinimumWorkingSetSize;
                internal UIntPtr MaximumWorkingSetSize;
                internal uint ActiveProcessLimit;
                internal IntPtr Affinity;
                internal uint PriorityClass;
                internal uint SchedulingClass;
            }

            [StructLayout(LayoutKind.Sequential)]
            internal struct JobObjectExtendedLimitInformation
            {
                internal BasicLimitInformation BasicLimitInformation;
                internal IoCounters IoInfo;
                internal UIntPtr ProcessMemoryLimit;
                internal UIntPtr JobMemoryLimit;
                internal UIntPtr PeakProcessMemoryUsed;
                internal UIntPtr PeakJobMemoryUsed;
            }

            [DllImport("kernel32.dll", CharSet = CharSet.Unicode)]
            internal static extern IntPtr CreateJobObject(
                IntPtr jobAttributes,
                string name);

            [DllImport("kernel32.dll")]
            [return: MarshalAs(UnmanagedType.Bool)]
            internal static extern bool SetInformationJobObject(
                IntPtr job,
                JobObjectInfoClass informationClass,
                IntPtr information,
                uint informationLength);

            [DllImport("kernel32.dll")]
            [return: MarshalAs(UnmanagedType.Bool)]
            internal static extern bool AssignProcessToJobObject(
                IntPtr job,
                IntPtr process);

            [DllImport("kernel32.dll")]
            [return: MarshalAs(UnmanagedType.Bool)]
            internal static extern bool CloseHandle(IntPtr handle);
        }
    }
}
