using System;
using System.IO;
using System.IO.Compression;
using System.Diagnostics;
using System.Threading.Tasks;
using System.Windows.Forms;
using System.Drawing;
using System.Security.Cryptography;
using System.Reflection;
using System.Linq;
using System.Net.NetworkInformation;
[assembly: AssemblyTitle("NIKO Setup")]
[assembly: AssemblyVersion("2.0.0.0")]

class Setup:Form{
    readonly string target=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"Programs","NIKO");
    readonly string zip=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"NIKO-2.0.0-win-x64.zip");
    const string Expected="HASH_VALUE";
    Label status=new Label();
    Button install=new Button();
    ProgressBar bar=new ProgressBar();
    bool running=false;
    bool update;
    void Progress(int value,string text){
        if(!IsHandleCreated)return;
        BeginInvoke((Action)(()=>{bar.Value=value;status.Text=text;}));
    }
    void CheckClosed(){
        if(IPGlobalProperties.GetIPGlobalProperties().GetActiveTcpListeners().Any(p=>p.Port==8765) || Process.GetProcessesByName("NIKO").Length>0)
            throw new IOException("Exit NIKO from the tray and close the desktop window, then retry.");
    }
    Setup(){
        Text="Install NIKO 2.0";
        Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        ClientSize=new Size(548,290);
        BackColor=Color.FromArgb(7,25,52);
        ForeColor=Color.LightCyan;
        StartPosition=FormStartPosition.CenterScreen;
        FormBorderStyle=FormBorderStyle.FixedDialog;
        MaximizeBox=false;
        Font=new Font("Segoe UI",11);
        update=Directory.Exists(target);
        var heading=new Label{Text="NIKO    /    Windows 2.0",ForeColor=Color.FromArgb(128,232,255),Font=new Font("Segoe UI",16,FontStyle.Bold)};
        heading.SetBounds(24,20,500,42);
        bar.SetBounds(26,188,492,8);
        status.SetBounds(24,73,498,108);
        status.Text=(update?"Upgrade from 1.0 through 1.9.0 and keep a backup of the existing app. Exit NIKO from the tray first.":"Install the desktop app, voice and local AI models. A desktop shortcut will be added.")+"\r\n\r\n"+target+"    /    8 GB required";
        install.Text=update?"Upgrade NIKO":"Install NIKO";
        install.ForeColor=Color.MidnightBlue;
        install.BackColor=Color.LightCyan;
        install.SetBounds(364,220,155,40);
        install.Click+=Start;
        Controls.AddRange(new Control[]{heading,status,bar,install});
        FormClosing+=(s,e)=>{e.Cancel=running;};
    }
    void Extract(){
        if(!File.Exists(zip))throw new IOException("Place NIKO-2.0.0-win-x64.zip beside this installer, then retry.");
        if(new DriveInfo(Path.GetPathRoot(target)).AvailableFreeSpace<8000000000L)throw new IOException("Free 8 GB on the destination drive before continuing.");
        if(update){
            string exe=Path.Combine(target,"NIKO.exe");
            if(!File.Exists(exe) || !new[]{"1.0.0.0","1.1.0.0","1.1.1.0","1.2.0.0","1.3.0.0","1.4.0.0","1.4.1.0","1.4.2.0","1.5.0.0","1.6.0.0","1.6.1.0","1.7.0.0","1.8.0.0","1.8.1.0","1.8.2.0","1.9.0.0"}.Contains(FileVersionInfo.GetVersionInfo(exe).FileVersion) || (File.GetAttributes(target)&FileAttributes.ReparsePoint)!=0)
                throw new IOException("Only a regular NIKO 1.0 through 1.9.0 installation can be upgraded. This folder was left untouched.");
            CheckClosed();
        }
        Progress(4,"Verifying the offline package...");
        using(var stream=File.OpenRead(zip))
        using(var sha=SHA256.Create()){
            if(BitConverter.ToString(sha.ComputeHash(stream)).Replace("-","").ToLowerInvariant()!=Expected)throw new IOException("Package verification failed. Place the original NIKO ZIP beside Setup.");
            stream.Position=0;
            var temp=Path.GetFullPath(target+".staging-"+Guid.NewGuid().ToString("N"));
            using(var archive=new ZipArchive(stream,ZipArchiveMode.Read)){
                long total=archive.Entries.Sum(e=>e.Length),done=0;
                int last=0;
                foreach(var item in archive.Entries){
                    var file=Path.GetFullPath(Path.Combine(temp,item.FullName));
                    if(!file.StartsWith(temp+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase))throw new IOException("Invalid package path");
                    Directory.CreateDirectory(Path.GetDirectoryName(file));
                    item.ExtractToFile(file);
                    done+=item.Length;
                    int pct=10+(int)(85*done/total);
                    if(pct!=last)Progress(pct,"Installing the app and local models... "+pct+"%");
                    last=pct;
                }
            }
            if(!File.Exists(Path.Combine(temp,"NIKO.exe")))throw new IOException("Incomplete application package.");
            if(update){
                CheckClosed();
                var backup=target+".backup-"+Guid.NewGuid().ToString("N");
                foreach(var name in new[]{".niko-schedule.sqlite",".niko-schedule.sqlite-wal",".niko-schedule.sqlite-shm",".niko-wake.json"}){
                    var f=Path.Combine(target,name);
                    if(File.Exists(f))File.Copy(f,Path.Combine(temp,name));
                }
                Directory.Move(target,backup);
                try{Directory.Move(temp,target);}
                catch{Directory.Move(backup,target);throw;}
            }else Directory.Move(temp,target);
        }
        Progress(100,"Finishing setup...");
    }
    void Shortcut(){
        string desktop=Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory);
        string path=Path.Combine(desktop,"NIKO.lnk");
        if(File.Exists(path))return;
        dynamic shell=Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
        dynamic shortcut=shell.CreateShortcut(path);
        shortcut.TargetPath=Path.Combine(target,"NIKO.exe");
        shortcut.WorkingDirectory=target;
        shortcut.Description="NIKO Desktop Assistant";
        shortcut.Save();
    }
    async void Start(object sender,EventArgs args){
        running=true;install.Enabled=false;
        status.Text="Checking and installing NIKO...\r\n\r\nThe offline AI models may take a few minutes to copy.";
        try{
            await Task.Run((Action)Extract);
            Shortcut();
            status.Text="NIKO is installed.\r\n\r\nOpen NIKO from your desktop. You can manage startup and background voice from the tray.";
            install.Click-=Start;
            install.Text="Open NIKO";
            install.Click+=(s,e)=>{Process.Start(Path.Combine(target,"NIKO.exe"));Close();};
        }catch(Exception ex){status.Text=ex.Message;}
        finally{running=false;install.Enabled=true;}
    }
    [STAThread]static int Main(string[] args){
        Application.EnableVisualStyles();
        var form=new Setup();
        if(args.Length==1 && args[0]=="--install"){
            try{form.Extract();form.Shortcut();return 0;}
            catch(Exception e){File.WriteAllText(Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"setup-errors.log"),e.ToString());return 1;}
        }
        Application.Run(form);
        return 0;
    }
}
