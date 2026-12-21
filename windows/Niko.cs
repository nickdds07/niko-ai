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
[assembly: AssemblyVersion("2.0.0.0")]
[assembly: AssemblyFileVersion("2.0.0.0")]

class RegionPicker : Form {
    Point origin;
    bool dragging;
    public Rectangle Selection;
    public RegionPicker(){
        FormBorderStyle=FormBorderStyle.None;
        StartPosition=FormStartPosition.Manual;
        Bounds=SystemInformation.VirtualScreen;
        ShowInTaskbar=false;
        DoubleBuffered=true;
        TopMost=true;
        BackColor=Color.FromArgb(3,11,28);
        Opacity=.32;
        Cursor=Cursors.Cross;
        KeyPreview=true;
        KeyDown+=(s,e)=>{ if(e.KeyCode==Keys.Escape)DialogResult=DialogResult.Cancel; };
        MouseDown+=(s,e)=>{
            if(e.Button!=MouseButtons.Left){ DialogResult=DialogResult.Cancel; return; }
            dragging=true; origin=e.Location; Capture=true;
        };
        MouseMove+=(s,e)=>{ if(dragging){Selection=Box(e.Location); Invalidate();} };
        MouseUp+=(s,e)=>{
            if(!dragging)return;
            dragging=false; Capture=false;
            Selection=RectangleToScreen(Box(e.Location));
            DialogResult=Selection.Width>=12 && Selection.Height>=12 ? DialogResult.OK : DialogResult.Cancel;
        };
    }
    Rectangle Box(Point p){
        return new Rectangle(Math.Min(p.X,origin.X),Math.Min(p.Y,origin.Y),
            Math.Abs(p.X-origin.X),Math.Abs(p.Y-origin.Y));
    }
    protected override void OnPaint(PaintEventArgs e){
        base.OnPaint(e);
        if(dragging){
            using(var pen=new Pen(Color.Cyan,5)) e.Graphics.DrawRectangle(pen,Selection);
        }else{
            foreach(var screen in Screen.AllScreens){
                var area=RectangleToClient(screen.WorkingArea);
                using(var font=new Font("Segoe UI",18,FontStyle.Bold))
                    e.Graphics.DrawString("Drag to select an area     /     Esc to cancel",font,Brushes.White,area.X+40,area.Y+40);
            }
        }
    }
}
class NikoWindow : Form {
    bool selecting, floating, quiet, wasMaximized;
    Rectangle original;
    readonly string positionFile=Path.Combine(Path.GetDirectoryName(Data),"globe-position.txt");
    [DllImport("user32.dll")] static extern bool ReleaseCapture();
    [DllImport("user32.dll")] static extern IntPtr SendMessage(IntPtr h,int msg,IntPtr w,IntPtr l);
    void SavePosition(){
        if(!floating || WindowState!=FormWindowState.Normal)return;
        try{File.WriteAllText(positionFile,Left+","+Top);}catch(IOException){}catch(UnauthorizedAccessException){}
    }
    static Point Fit(Point p,Size size){
        var area=Screen.FromPoint(p).WorkingArea;
        return new Point(Math.Max(area.Left,Math.Min(p.X,area.Right-size.Width)),
            Math.Max(area.Top,Math.Min(p.Y,area.Bottom-size.Height)));
    }
    void SetFloating(bool on){
        if(on==floating || selecting)return;
        if(on){
            wasMaximized=WindowState==FormWindowState.Maximized;
            if(WindowState!=FormWindowState.Normal)WindowState=FormWindowState.Normal;
            original=Bounds;
            Rectangle area=Screen.FromControl(this).WorkingArea;
            MinimumSize=Size.Empty;
            FormBorderStyle=FormBorderStyle.None;
            Size=new Size(264,324);
            Point point=new Point(area.Right-Width-22,area.Bottom-Height-22);
            try{
                var parts=File.ReadAllText(positionFile).Split(',');
                int x,y;
                if(parts.Length==2 && Int32.TryParse(parts[0],out x) && Int32.TryParse(parts[1],out y))point=new Point(x,y);
            }catch(IOException){}catch(UnauthorizedAccessException){}
            Location=Fit(point,Size);
            using(var shape=new System.Drawing.Drawing2D.GraphicsPath()){
                const int d=48;
                shape.AddArc(0,0,d,d,180,90);shape.AddArc(Width-d,0,d,d,270,90);
                shape.AddArc(Width-d,Height-d,d,d,0,90);shape.AddArc(0,Height-d,d,d,90,90);
                shape.CloseFigure();
                Region=new Region(shape);
            }
            TopMost=true;
        }else{
            SavePosition();
            Opacity=1;
            TopMost=false;
            Region=null;
            FormBorderStyle=FormBorderStyle.Sizable;
            MinimumSize=new Size(460,540);
            Bounds=new Rectangle(Fit(original.Location,original.Size),original.Size);
            if(wasMaximized)WindowState=FormWindowState.Maximized;
        }
        floating=on;
        quiet=false;
    }
    void MoveGlobe(){
        if(!floating || selecting || (Control.MouseButtons & MouseButtons.Left)==0)return;
        ReleaseCapture();
        SendMessage(Handle,0x00A1,(IntPtr)2,IntPtr.Zero);
        Location=Fit(Location,Size);
        SavePosition();
    }
    async void SelectArea(CoreWebView2 core){
        if(selecting || core.Source!=Home)return;
        selecting=true;
        string message="cancel";
        try{
            Opacity=0;
            await Task.Delay(150);
            using(var picker=new RegionPicker()){
                if(picker.ShowDialog()==DialogResult.OK){
                    Rectangle r=picker.Selection;
                    picker.Hide();
                    await Task.Delay(160);
                    if((long)r.Width*r.Height>16000000)message="large";
                    else using(var bmp=new Bitmap(r.Width,r.Height))
                    using(var graphics=Graphics.FromImage(bmp))
                    using(var output=new MemoryStream()){
                        graphics.CopyFromScreen(r.Location,Point.Empty,r.Size);
                        bmp.Save(output,System.Drawing.Imaging.ImageFormat.Png);
                        message=output.Length>24000000?"large":"data:image/png;base64,"+Convert.ToBase64String(output.ToArray());
                    }
                }
            }
        }catch(Exception){message="failed";}
        finally{
            selecting=false;
            if(!IsDisposed){
                Opacity=1;
                Activate();
                if(core.Source==Home)core.PostWebMessageAsString(message);
            }
        }
    }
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
        FormClosing+=delegate{SavePosition();};
        Shown+=Start;
    }
    async void Start(object sender,EventArgs args){
        var timer=new System.Windows.Forms.Timer{Interval=300};
        timer.Tick+=delegate {
            if(floating && !selecting){
                double target=quiet && !Bounds.Contains(Cursor.Position) ? .73:1.0;
                if(Math.Abs(Opacity-target)>.01)Opacity=target;
            }
            if(show.WaitOne(0)){
                if(floating && !selecting){
                    SetFloating(false);
                    view.CoreWebView2.ExecuteScriptAsync("window.restoreNiko && window.restoreNiko()");
                }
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
            core.WebMessageReceived+=(s,e)=>{
                if(e.Source!=Home || selecting)return;
                string cmd;
                try{cmd=e.TryGetWebMessageAsString();}catch(ArgumentException){return;}
                if(cmd=="float")SetFloating(true);
                else if(cmd=="expand")SetFloating(false);
                else if(cmd=="drag")MoveGlobe();
                else if(cmd=="quiet")quiet=true;
                else if(cmd=="active")quiet=false;
                else if(e.WebMessageAsJson=="\"select-region\"")SelectArea(core);
            };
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
