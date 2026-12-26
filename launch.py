import hashlib,json,os,sys,subprocess,plistlib,zipfile,re,traceback,time,datetime,tempfile
from pathlib import Path
root=Path(__file__).resolve().parent
out=root/'evidence'
archive=root/'simulator-app.zip'
contract=json.loads((root/'contract.json').read_bytes())
bid=contract['bundle']
def sha(b):return hashlib.sha256(b).hexdigest()
def check(t,label):
 if not t:raise ValueError(label)
def write(n,x):(out/n).write_text(json.dumps(x,indent=2,sort_keys=True),encoding='utf8')
def details(b):return dict(size=len(b),sha256=sha(b))
def bundle(files):
 check(len(files)==58 and files==contract['files'],'bundle contents changed')
def verify_zip(path):
 check(sha(path.read_bytes())==contract['zip']=='83b3949b794492afa8b359cf75283bd897149eed6651b3bee352f544f4bb7919','app ZIP identity')
 with zipfile.ZipFile(path) as z:
  names=[n for n in z.namelist() if not n.endswith('/')]
  check(len(names)==len(set(names))==58 and all(n.startswith('Runner.app/') for n in names),'membership')
  bundle({n[11:]:details(z.read(n)) for n in names})
  p=plistlib.loads(z.read('Runner.app/Info.plist'))
  check(p['CFBundleIdentifier']==bid and p['CFBundleExecutable']=='Runner' and p['DTSDKName']=='iphonesimulator26.5','Info')
def inventory(path,label):
 files={};modes={}
 for f in path.rglob('*'):
  check(not f.is_symlink(),'symlink')
  if f.is_file():
   k=f.relative_to(path).as_posix();files[k]=details(f.read_bytes());modes[k]=oct(f.stat().st_mode&511)
 write(label+'.json',files);write(label+'-modes.json',modes);bundle(files)
def choose(runtimes,devices):
 choices=[]
 for r in runtimes:
  k=r['identifier']
  if not r.get('isAvailable') or not re.fullmatch(r'com[.]apple[.]CoreSimulator[.]SimRuntime[.]iOS-27-[0-9]+(?:-[0-9]+)?',k):continue
  for d in devices.get(k,[]):
   t=d.get('deviceTypeIdentifier','')
   if d.get('isAvailable') and t=='com.apple.CoreSimulator.SimDeviceType.iPhone-17':
    choices.append((tuple(map(int,r['version'].split('.'))),t,k))
 check(choices,'No available standard iOS 27 iPhone 17 template')
 return max(choices)[1:]
commands=[]
def cmd(name,*args,required=True,timeout=100):
 args=list(map(str,args));start=time.monotonic()
 try:
  p=subprocess.run(args,capture_output=True,timeout=timeout)
  code=p.returncode;stdout=p.stdout;stderr=p.stderr
 except (OSError,subprocess.TimeoutExpired) as e:
  code=-999;stdout=getattr(e,'stdout',None) or b'';stderr=(getattr(e,'stderr',None) or b'')+str(e).encode()
 (out/(name+'.out')).write_bytes(stdout);(out/(name+'.err')).write_bytes(stderr)
 commands.append(dict(name=name,args=args,code=code,required=required,seconds=round(time.monotonic()-start,3)));write('commands.json',commands)
 if required:check(code==0,'command '+name)
 return stdout.decode(errors='replace').strip()
def sim(label,*args,**kw):return cmd(label,'xcrun','simctl',*args,**kw)
def same_process(ps,pid):
 return any(re.match(r'^\s*'+str(pid)+r'\s+',l) and 'Runner.app/Runner' in l for l in ps.splitlines())
def boot_and_install(udid,path):
 # Never repeat an uncertain installation. Use only the newly created device.
 sim('boot','boot',udid,timeout=180)
 sim('bootstatus','bootstatus',udid,timeout=600)
 sim('install','install',udid,path,timeout=300)

def main():
 commands.clear()
 out.mkdir(exist_ok=True);check(not list(out.iterdir()),'fresh evidence directory required')
 state=dict(revision='4C2A-R1',state='INCOMPLETE',started=datetime.datetime.now(datetime.timezone.utc).isoformat(),environment={k:os.getenv(k) for k in ['GITHUB_SHA','GITHUB_RUN_ID','GITHUB_RUN_ATTEMPT','RUNNER_ARCH','ImageOS','ImageVersion']})
 write('status.json',state);udid=None
 try:
  write('inputs.json',{k:sha((root/k).read_bytes()) for k in ['launch.py','contract.json','.github/workflows/ios42.yml','simulator-app.zip']})
  verify_zip(archive)
  check(cmd('commit','git','rev-parse','HEAD')==os.environ['GITHUB_SHA'],'commit')
  cmd('macos','sw_vers');check(cmd('arch','uname','-m')=='arm64','ARM64 required')
  cmd('developer','xcode-select','-p')
  check(cmd('xcode','xcodebuild','-version').startswith('Xcode 27.'),'Xcode 27 required')
  cmd('sdk','xcrun','--sdk','iphonesimulator','--show-sdk-version')
  rt=json.loads(sim('runtimes','list','runtimes','-j'))['runtimes']
  devices=json.loads(sim('devices','list','devices','-j'))['devices']
  device,runtime=choose(rt,devices);state.update(device=device,runtime=runtime)
  with tempfile.TemporaryDirectory() as tmp:
   path=Path(tmp)/'Runner.app'
   cmd('extract','ditto','-x','-k',archive,tmp);inventory(path,'source')
   for label,item in [('bundle',path),('runner',path/'Runner')]:
    cmd('strict-'+label,'codesign','--verify','--strict','--verbose=4',item,required=False)
   for i,k in enumerate(['Runner','Runner.debug.dylib','__preview.dylib','Frameworks/Flutter.framework/Flutter','Frameworks/App.framework/App','Frameworks/sqlite3.framework/sqlite3','Frameworks/objective_c.framework/objective_c']):
    check('arm64' in cmd('arch-'+str(i),'xcrun','lipo','-archs',path/k).split(),'binary '+k)
    cmd('load-'+str(i),'xcrun','otool','-l',path/k)
   new=sim('create','create','O01-4C2A-'+os.environ['GITHUB_RUN_ID'],device,runtime)
   check(re.fullmatch('[A-Fa-f0-9-]{36}',new),'UDID');udid=new;state['udid']=udid
   write('status.json',state)
   boot_and_install(udid,path)
   dest=Path(sim('installed-path','get_app_container',udid,bid,'app',timeout=180))
   check(dest.is_absolute() and dest.name=='Runner.app' and dest.is_dir(),'app path')
   inventory(dest,'installed')
   reply=sim('launch','launch',udid,bid,timeout=180)
   m=re.search(re.escape(bid)+r':\s*(\d+)',reply);check(m,'launch PID')
   pid=m[1];state['pid']=pid
   for i in (1,2):
    time.sleep(10)
    ps=cmd('process-'+str(i),'ps','-p',pid,'-o','pid=,command=',required=False)
    sim('screen-'+str(i),'io',udid,'screenshot',out/('screen-'+str(i)+'.png'),required=False)
    check(same_process(ps,pid),'Runner process not observed')
    check((out/('screen-'+str(i)+'.png')).read_bytes().startswith(b'\x89PNG'),'screenshot')
   inventory(dest,'postlaunch')
   guest=sim('guest-arch','spawn',udid,'uname','-m',required=False,timeout=45)
   if commands[-1]['code']==0:check(guest=='arm64','guest architecture')
   state['state']='REVIEW_REQUIRED'
 except BaseException:
  (out/'failure.txt').write_text(traceback.format_exc());traceback.print_exc()
 finally:
  if udid:
   if any(x['name']=='install' for x in commands):sim('log','spawn',udid,'log','show','--last','3m','--style','compact','--predicate','process == "Runner" OR eventMessage CONTAINS "'+bid+'"',required=False,timeout=60)
   sim('shutdown','shutdown',udid,required=False,timeout=60)
  state['finished']=datetime.datetime.now(datetime.timezone.utc).isoformat();write('status.json',state)
  write('manifest.json',{f.name:sha(f.read_bytes()) for f in out.iterdir() if f.is_file()})
 print(state['state']);return int(state['state']!='REVIEW_REQUIRED')
if __name__=='__main__':sys.exit(main())
