using System;
using System.IO;
using System.IO.Compression;
using System.Diagnostics;
using System.Threading.Tasks;
using System.Windows.Forms;
using System.Drawing;
using System.Security.Cryptography;
using System.Reflection;
[assembly: AssemblyTitle("NIKO Setup")]
[assembly: AssemblyVersion("1.0.0.0")]

class Setup:Form{
    readonly string target=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"Programs","NIKO");
    readonly string zip=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"NIKO-1.0.0-win-x64.zip");
    const string Expected="HASH_VALUE";
    Label status=new Label();
    Button install=new Button();
    bool running=false;
    Setup(){
        Text="Install NIKO 1.0";
        Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        ClientSize=new Size(510,230);
        BackColor=Color.FromArgb(7,25,52);
        ForeColor=Color.LightCyan;
        StartPosition=FormStartPosition.CenterScreen;
        FormBorderStyle=FormBorderStyle.FixedDialog;
        MaximizeBox=false;
        Font=new Font("Segoe UI",11);
        status.SetBounds(24,22,466,144);
        status.Text="NIKO Desktop Assistant   /   1.0.0\r\n\r\nInstall for this Windows account and add a desktop shortcut. Keep at least 4 GB free.\r\n\r\n"+target;
        install.Text="Install NIKO";
        install.ForeColor=Color.MidnightBlue;
        install.BackColor=Color.LightCyan;
        install.SetBounds(328,171,155,40);
        install.Click+=Start;
        Controls.AddRange(new Control[]{status,install});
        FormClosing+=(s,e)=>{e.Cancel=running;};
    }
    void Extract(){
        if(Directory.Exists(target))throw new IOException("NIKO already has an installation folder. Nothing was overwritten.");
        using(var stream=File.OpenRead(zip))
        using(var sha=SHA256.Create()){
            if(BitConverter.ToString(sha.ComputeHash(stream)).Replace("-","").ToLowerInvariant()!=Expected)throw new IOException("Package verification failed. Place the original NIKO ZIP beside Setup.");
            stream.Position=0;
            var temp=target+".staging-"+Guid.NewGuid().ToString("N");
            using(var archive=new ZipArchive(stream,ZipArchiveMode.Read)){
                archive.ExtractToDirectory(temp);
            }
            Directory.Move(temp,target);
        }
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
