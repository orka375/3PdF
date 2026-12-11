using System;
using System.Diagnostics;
using System.IO;
using System.Net;
using System.Threading.Tasks;
using System.Windows.Forms;

// Build with scripts/build_launcher.ps1. Keep the EXE in the project directory.
internal sealed class ServerLauncher : Form
{
    private readonly string root = AppDomain.CurrentDomain.BaseDirectory;
    private readonly Label status = new Label { AutoSize = true, Text = "Server wird gestartet ...", Left = 20, Top = 20 };
    private readonly Button dev = new Button { Text = "DEV öffnen", Left = 20, Top = 60, Width = 130, Enabled = false };
    private readonly Button guest = new Button { Text = "Gast öffnen", Left = 160, Top = 60, Width = 130, Enabled = false };
    private readonly TextBox output = new TextBox { Left = 20, Top = 105, Width = 560, Height = 230, Multiline = true, ReadOnly = true, ScrollBars = ScrollBars.Vertical, Anchor = AnchorStyles.Top | AnchorStyles.Bottom | AnchorStyles.Left | AnchorStyles.Right };
    private Process server;
    private bool closing;

    [STAThread]
    private static void Main()
    {
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        Application.Run(new ServerLauncher());
    }

    private ServerLauncher()
    {
        Text = "3 PdF – Serverstart";
        ClientSize = new System.Drawing.Size(600, 360);
        MinimumSize = new System.Drawing.Size(620, 400);
        StartPosition = FormStartPosition.CenterScreen;
        Controls.AddRange(new Control[] { status, dev, guest, output });
        dev.Click += delegate { Open("dev"); };
        guest.Click += delegate { Open("gast"); };
        Shown += async delegate { await StartServer(); };
        FormClosing += delegate { closing = true; StopOwnedServer(); };
    }

    private void Log(string line)
    {
        if (line == null || closing || IsDisposed) return;
        try { BeginInvoke((Action)(() => { if (!closing) output.AppendText(line + Environment.NewLine); })); }
        catch (InvalidOperationException) { }
    }

    private static void Open(string view)
    {
        try { Process.Start(new ProcessStartInfo("http://127.0.0.1:8000/" + view + "/") { UseShellExecute = true }); }
        catch (Exception error) { MessageBox.Show(error.Message, "Browser konnte nicht geöffnet werden"); }
    }

    private static bool Ready()
    {
        try
        {
            var request = (HttpWebRequest)WebRequest.Create("http://127.0.0.1:8000/dev/");
            request.Timeout = 700;
            request.Proxy = null;
            using (var response = request.GetResponse())
            using (var reader = new StreamReader(response.GetResponseStream()))
                if (!reader.ReadToEnd().Contains("data-workspace=\"dev\"")) return false;
            var login = (HttpWebRequest)WebRequest.Create("http://127.0.0.1:8000/login/");
            login.Timeout = 2000;
            login.Proxy = null;
            login.AllowAutoRedirect = false;
            using (var response = (HttpWebResponse)login.GetResponse())
            using (var reader = new StreamReader(response.GetResponseStream()))
                return response.StatusCode == HttpStatusCode.OK && reader.ReadToEnd().Contains("login-choices");
        }
        catch (WebException) { return false; }
    }

    private async Task StartServer()
    {
        try
        {
            if (!File.Exists(Path.Combine(root, "scripts", "local_dev.py")))
                throw new InvalidOperationException("Die EXE muss im 3PdF-Projektordner liegen.");
            bool existing = await Task.Run((Func<bool>)Ready);
            if (!existing)
            {
                var python = Path.Combine(root, ".venv", "Scripts", "python.exe");
                if (!File.Exists(python)) python = "python.exe";
                server = new Process { StartInfo = new ProcessStartInfo(python, "-u scripts/local_dev.py serve") {
                    WorkingDirectory = root, UseShellExecute = false, CreateNoWindow = true,
                    RedirectStandardOutput = true, RedirectStandardError = true
                }};
                server.StartInfo.EnvironmentVariables["PYTHONIOENCODING"] = "utf-8";
                server.OutputDataReceived += (sender, args) => Log(args.Data);
                server.ErrorDataReceived += (sender, args) => Log(args.Data);
                server.Start();
                server.BeginOutputReadLine();
                server.BeginErrorReadLine();
                bool ready = false;
                for (int attempt = 0; attempt < 60 && !closing; attempt++)
                {
                    if (server.HasExited) throw new InvalidOperationException("Serverstart fehlgeschlagen. Details stehen unten im Protokoll.");
                    if (await Task.Run((Func<bool>)Ready)) { ready = true; break; }
                    await Task.Delay(500);
                }
                if (closing) return;
                if (!ready) throw new InvalidOperationException("Der Server antwortet noch nicht. Bitte das Protokoll prüfen.");
            }
            if (closing) return;
            status.Text = existing ? "Server läuft bereits · http://127.0.0.1:8000/" : "Server läuft · Fenster zum Beenden schliessen.";
            dev.Enabled = guest.Enabled = true;
            Open("login");
        }
        catch (Exception error)
        {
            StopOwnedServer();
            if (!closing) { status.Text = "Server konnte nicht gestartet werden."; Log(error.Message); }
        }
    }

    private void StopOwnedServer()
    {
        if (server == null) return;
        try
        {
            if (!server.HasExited)
            {
                // A Python virtual environment may create a second interpreter process.
                using (var stop = Process.Start(new ProcessStartInfo("taskkill.exe", "/PID " + server.Id + " /T /F") {
                    UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true, RedirectStandardError = true
                })) { stop.WaitForExit(5000); }
            }
        }
        catch (InvalidOperationException) { }
        catch (System.ComponentModel.Win32Exception) { }
    }
}
