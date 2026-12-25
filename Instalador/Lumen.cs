// Inicializador de instalação por usuário. Não pede privilégio de administrador.
using System;
using System.IO;
using System.Diagnostics;
using System.Reflection;
using System.Windows.Forms;
[assembly: AssemblyTitle("Lumen")]
[assembly: AssemblyProduct("Lumen")]
[assembly: AssemblyCompany("ReiLouco")]
[assembly: AssemblyFileVersion("0.1.5.0")]
[assembly: AssemblyVersion("0.1.5.0")]
class Launcher {
    [STAThread] static int Main(string[] args) {
        string mode=args.Length==0?"--abrir":args[0];
        bool check=mode=="--verificar";
        if(args.Length>1)return 2;
        try {
            string root=Path.GetFullPath(AppDomain.CurrentDomain.BaseDirectory);
            string app=Path.Combine(root,"Aplicativo");
            string module="Lumen.pyw",rest=args.Length==0?"":mode;
            switch(mode) {
                case "--abrir": case "--logon": case "--bandeja": case "--idioma":
                case "--transferir": case "--galeria": case "--novidades":
                case "--termico": case "--festas": break;
                case "--conexoes": case "--verificar":
                    module="Conexoes.pyw";rest=check?mode:"";break;
                case "--restaurar":module="Restaurar Lumen.pyw";rest="";break;
                case "--guia":
                    Process.Start(new ProcessStartInfo(Path.Combine(app,"Primeiros passos.html")) {UseShellExecute=true});return 0;
                default:return 2;
            }
            string host=Path.Combine(app,@"runtime\pythonw.exe");
            string target=Path.Combine(app,module);
            if(!File.Exists(host)||!File.Exists(target)||!File.Exists(Path.Combine(app,@"runtime\python314.dll")))
                throw new FileNotFoundException("Faltam componentes do aplicativo.");
            var info=new ProcessStartInfo(host,"-I -B -X utf8 \""+target+"\" "+rest);
            info.WorkingDirectory=app;
            info.UseShellExecute=false;
            info.CreateNoWindow=true;
            using(var child=Process.Start(info)){
                if(child==null)throw new IOException("O aplicativo não abriu.");
                if(check) {
                    if(!child.WaitForExit(30000)) return 4;
                    return child.ExitCode;
                }
            }
            return 0;
        } catch(Exception e) {
            if(!check) MessageBox.Show("Não foi possível iniciar o Lumen.\n\n"+e.Message+
                "\n\nExecute o instalador novamente e escolha Reparar.","Lumen",MessageBoxButtons.OK,MessageBoxIcon.Warning);
            return 1;
        }
    }
}
