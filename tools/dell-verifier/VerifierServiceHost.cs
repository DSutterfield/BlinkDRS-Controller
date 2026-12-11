// BlinkDRS protected verifier host1.0.0,2026-12-10. Own child family only.
using System;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.ServiceProcess;
class VerifierServiceHost : ServiceBase {
 IntPtr job=IntPtr.Zero; Process child; bool stopping;
 [StructLayout(LayoutKind.Sequential)] struct Basic { public long ptime,jtime; public uint flags; public UIntPtr min,max; public uint active; public UIntPtr affinity; public uint priority,schedule; }
 [StructLayout(LayoutKind.Sequential)] struct Io { public ulong a,b,c,d,e,f; }
 [StructLayout(LayoutKind.Sequential)] struct Extended { public Basic basic; public Io io; public UIntPtr processMem,jobMem,peakProcess,peakJob; }
 [DllImport("kernel32.dll",CharSet=CharSet.Unicode)] static extern IntPtr CreateJobObject(IntPtr a,string n);
 [DllImport("kernel32.dll")] static extern bool SetInformationJobObject(IntPtr h,int c,ref Extended p,uint n);
 [DllImport("kernel32.dll")] static extern bool AssignProcessToJobObject(IntPtr h,IntPtr p);
 [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr h);
 public VerifierServiceHost(){ServiceName="BlinkDRSVerifier";CanStop=true;AutoLog=true;}
 protected override void OnStart(string[] args){
  string root=AppDomain.CurrentDomain.BaseDirectory.TrimEnd('\\');
  job=CreateJobObject(IntPtr.Zero,null); Extended limits=new Extended();limits.basic.flags=0x2000;
  if(job==IntPtr.Zero||!SetInformationJobObject(job,9,ref limits,(uint)Marshal.SizeOf(limits)))throw new InvalidOperationException("Private verifier job creation failed");
  var start=new ProcessStartInfo(Path.Combine(root,"runtime","python","python.exe"),"-I -B \""+Path.Combine(root,"app","verifier_service.py")+"\" \""+root+"\"");
  start.UseShellExecute=false;start.CreateNoWindow=true;start.WorkingDirectory=root;
  start.EnvironmentVariables["PATH"]=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Windows),"System32");
  child=Process.Start(start);
  if(!AssignProcessToJobObject(job,child.Handle)){child.Kill();throw new InvalidOperationException("Private verifier containment failed");}
  child.Exited+=(s,e)=>{if(!stopping)Environment.Exit(1);};child.EnableRaisingEvents=true;if(child.HasExited)Environment.Exit(1);
 }
 protected override void OnStop(){stopping=true;if(job!=IntPtr.Zero){CloseHandle(job);job=IntPtr.Zero;}if(child!=null)child.WaitForExit(5000);}
 public static void Main(){Run(new VerifierServiceHost());}
}
