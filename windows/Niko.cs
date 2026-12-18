using System;
using System.IO;
using System.Threading;
using System.Threading.Tasks;
using System.Diagnostics;
using System.Drawing;
using System.Windows.Forms;
using System.Reflection;
using System.Runtime.InteropServices;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;
[assembly: AssemblyTitle("NIKO")]
[assembly: AssemblyProduct("NIKO Desktop Assistant")]
[assembly: AssemblyVersion("1.0.0.0")]
[assembly: AssemblyFileVersion("1.0.0.0")]

class NikoWindow : Form {
    static readonly string Root = AppDomain.CurrentDomain.BaseDirectory;
    static readonly string Data = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"NIKO","WebView");
    const string Home="http://127.0.0.1:8765/";
    const string Single=@"Local\NIKO.Desktop.v1";
    static EventWaitHandle show;
    readonly WebView2 view=new WebView2();
    readonly Label loading=new Label();
    [DllImport("user32.dll")] static extern bool SetProcessDPIAware();
    [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr handle);
    static void LaunchServer(){
        var start=new ProcessStartInfo(Path.Combine(Root,@"runtime\pythonw.exe"),"-E -s -B launch.py --no-browser");
        start.WorkingDirectory=Root;
        start.UseShellExecute=false;
        start.CreateNoWindow=true;
        using(var child=Process.Start(start)){
            if(!child.WaitForExit(85000) || child.ExitCode!=0)
                throw new Exception("NIKO could not start. Check startup-errors.log in the application folder.");
        }
    }
    NikoWindow(){
        Text="NIKO";
        Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        BackColor=Color.FromArgb(3,11,32);
        ClientSize=new Size(Math.Min(1200,Screen.PrimaryScreen.WorkingArea.Width-60), Math.Min(780,Screen.PrimaryScreen.WorkingArea.Height-90));
        MinimumSize=new Size(460,540);
        StartPosition=FormStartPosition.CenterScreen;
        loading.Text="Starting NIKO...";
        loading.Font=new Font("Segoe UI",17);
        loading.ForeColor=Color.LightCyan;
        loading.Dock=DockStyle.Fill;
        loading.TextAlign=ContentAlignment.MiddleCenter;
        view.Dock=DockStyle.Fill;
        view.DefaultBackgroundColor=BackColor;
        Controls.Add(loading);
        Controls.Add(view);
        Shown+=Start;
    }
    async void Start(object sender,EventArgs args){
        var timer=new System.Windows.Forms.Timer{Interval=300};
        timer.Tick+=delegate {
            if(show.WaitOne(0)){
                if(WindowState==FormWindowState.Minimized) WindowState=FormWindowState.Normal;
                Activate();SetForegroundWindow(Handle);
            }
        };
        timer.Start();
        FormClosed+=delegate {timer.Dispose();};
        try{
            await Task.Run((Action)LaunchServer);
            if(IsDisposed)return;
            var env=await CoreWebView2Environment.CreateAsync(null,Data);
            await view.EnsureCoreWebView2Async(env);
            var core=view.CoreWebView2;
            core.Settings.AreDevToolsEnabled=false;
            core.Settings.IsStatusBarEnabled=false;
            core.Settings.AreDefaultContextMenusEnabled=false;
            core.NavigationStarting+=(s,e)=>{ if(e.Uri!=Home) e.Cancel=true; };
            core.NewWindowRequested+=(s,e)=>{
                e.Handled=true;
                Uri url;
                if(Uri.TryCreate(e.Uri,UriKind.Absolute,out url) && url.Scheme=="https")
                    Process.Start(new ProcessStartInfo(url.AbsoluteUri){UseShellExecute=true});
            };
            core.PermissionRequested+=(s,e)=>{
                if(!e.Uri.StartsWith(Home,StringComparison.Ordinal) || e.PermissionKind!=CoreWebView2PermissionKind.Microphone)
                    e.State=CoreWebView2PermissionState.Deny;
            };
            core.NavigationCompleted+=(s,e)=>{
                if(e.IsSuccess) loading.Hide();
                else loading.Text="NIKO is offline. Close this window and reopen NIKO.";
            };
            core.Navigate(Home);
        }catch(Exception ex){
            if(!IsDisposed)loading.Text="NIKO could not open.\n"+ex.Message;
        }
    }
    [STAThread] static int Main(string[] args){
        SetProcessDPIAware();
        Application.EnableVisualStyles();
        try{
            if(Array.IndexOf(args,"--background")>=0){LaunchServer();return 0;}
            bool first;
            using(var gate=new Mutex(true,Single,out first))
            using(show=new EventWaitHandle(false,EventResetMode.AutoReset,Single+".Open")){
                if(!first){show.Set();return 0;}
                Application.Run(new NikoWindow());
            }
            return 0;
        }catch(Exception ex){MessageBox.Show(ex.Message,"NIKO");return 1;}
    }
}
