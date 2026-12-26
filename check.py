import unittest,tempfile,zipfile,contextlib,io,os,shutil,json
from unittest.mock import patch
from pathlib import Path
import launch as a
runtime='com.apple.CoreSimulator.SimRuntime.iOS-27-1'
rt=[dict(identifier=runtime,isAvailable=True,version='27.1')]
dev={runtime:[dict(deviceTypeIdentifier='com.apple.CoreSimulator.SimDeviceType.iPhone-17',isAvailable=True)]}
class Tests(unittest.TestCase):
 def test_specialized_runtime(self):
  k=runtime+'-iPhone19-4'
  self.assertRaises(ValueError,a.choose,[dict(rt[0],identifier=k)],{k:dev[runtime]})
 def test_duo_only(self):
  self.assertRaises(ValueError,a.choose,rt,{runtime:[dict(dev[runtime][0],deviceTypeIdentifier='com.apple.CoreSimulator.SimDeviceType.iPhone-Duo')]})
 def test_scoped_calls(self):
  with patch.object(a,'sim') as sim:
   a.boot_and_install('test-udid','Runner.app')
   self.assertEqual([c.args[1] for c in sim.call_args_list],['boot','bootstatus','install'])
   self.assertTrue(all(c.args[2]=='test-udid' for c in sim.call_args_list))
 def test_timeout_stops(self):
  with patch.object(a,'sim',side_effect=[None,TimeoutError()]) as sim:
   self.assertRaises(TimeoutError,a.boot_and_install,'test-udid','Runner.app')
   self.assertEqual(sim.call_count,2)
 def test_install_once(self):
  with patch.object(a,'sim',side_effect=[None,None,TimeoutError()]) as sim:
   self.assertRaises(TimeoutError,a.boot_and_install,'test-udid','Runner.app')
   self.assertEqual(sim.call_count,3)
 def test_boot_failure_archive(self):self.simulate('bootstatus')
 def test_zip(self):a.verify_zip(a.archive)
 def test_missing(self):
  d=a.contract['files'].copy();d.pop('Runner')
  self.assertRaises(ValueError,a.bundle,d)
 def test_altered(self):self.assertRaises(ValueError,a.bundle,dict(a.contract['files'],Runner={}))
 def test_no_runtime(self):self.assertRaises(ValueError,a.choose,[],dev)
 def test_offline(self):self.assertRaises(ValueError,a.choose,[dict(rt[0],isAvailable=False)],dev)
 def test_no_device(self):self.assertRaises(ValueError,a.choose,rt,{})
 def test_wrong_pid(self):self.assertFalse(a.same_process(' 123 /Runner.app/Runner','12'))
 def test_wrong_process(self):self.assertFalse(a.same_process(' 12 /Other.app/Other','12'))
 def test_inventory(self):
  with tempfile.TemporaryDirectory() as d:
   with zipfile.ZipFile(a.archive) as z:z.extractall(d)
   with patch.object(a,'out',Path(d)):a.inventory(Path(d)/'Runner.app','check')
 def simulate(self,fail):
  def fake(label,*args,**kwargs):
   if label==fail:raise ValueError('injected')
   a.commands.append(dict(name=label,code=0))
   if label=='extract':
    with zipfile.ZipFile(a.archive) as z:z.extractall(args[-1])
    shutil.copytree(Path(args[-1])/'Runner.app',dest)
   if label.startswith('screen-'):Path(args[-1]).write_bytes(b'\x89PNG')
   if label.startswith('arch'):return 'arm64'
   if label.startswith('process-'):return ' 123 /Runner.app/Runner'
   return {'commit':'test','xcode':'Xcode 27.1','guest-arch':'arm64','devices':json.dumps(dict(devices=dev)),'runtimes':json.dumps(dict(runtimes=rt)),'create':'a'*36,'installed-path':str(dest),'launch':a.bid+': 123'}.get(label,'')
  with tempfile.TemporaryDirectory() as d:
   dest=Path(d).resolve()/'Runner.app';out=Path(d)/'evidence'
   with patch.object(a,'out',out),patch.object(a,'cmd',fake),patch.object(a.time,'sleep'),patch.dict(os.environ,GITHUB_SHA='test',GITHUB_RUN_ID='1'),contextlib.redirect_stderr(io.StringIO()),contextlib.redirect_stdout(io.StringIO()):
    self.assertEqual(a.main(),int(bool(fail)))
    self.assertEqual(json.loads((out/'status.json').read_bytes())['state'],'INCOMPLETE' if fail else 'REVIEW_REQUIRED')
    m=json.loads((out/'manifest.json').read_bytes());self.assertTrue(all(a.sha((out/k).read_bytes())==v for k,v in m.items()))
 def test_mock(self):self.simulate(None)
 def test_install_error(self):self.simulate('install')
 def test_launch_error(self):self.simulate('launch')
if __name__=='__main__':unittest.main(verbosity=2)
