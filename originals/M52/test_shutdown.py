"""Exercise the Colab entrypoint with local, simulated services only."""
import sys,types,tempfile,io,time
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import Mock,patch
import launch as L

def tests():
    colab=types.ModuleType('google.colab')
    google=types.ModuleType('google')
    google.colab=colab
    colab.runtime=Mock()
    drive=colab.drive=Mock()
    release=colab.runtime.unassign
    modules={'google':google,'google.colab':colab,'cupy':Mock()}
    with tempfile.TemporaryDirectory() as td,patch.dict(sys.modules,modules),patch.object(L,'device_info',return_value=dict(gpu='fake',free_bytes=10**11)),patch.object(L,'Ops'),patch.object(L,'smoke') as smoke,patch.object(L,'solve') as solve,patch.object(L.threading,'Timer') as timer:
        root=Path(td)/'MyDrive/Osprey/Colab-100CU-v1'
        folder=root/'Open-air-FP64-v1'
        def attempt(error=None,mode='test',rate=12.35,auto=True,expect_release=False):
            release.reset_mock()
            timer.reset_mock()
            out=io.StringIO()
            with redirect_stdout(out):
                try:L.run(mode,rate,6.25,3.,10.,time.monotonic(),td,auto_disconnect=auto)
                except (Exception,KeyboardInterrupt) as exc:
                    if not error or error not in str(exc):raise
                    assert 'Osprey stopped during' in out.getvalue()
                else:assert not error
            assert release.call_count==int(expect_release),out.getvalue()
            if timer.called:timer.return_value.cancel.assert_called()
            return out.getvalue()
        attempt('CU_PER_HOUR',rate=0.)
        drive.mount.assert_not_called()
        drive.mount.side_effect=OSError('mount failed')
        attempt('mount failed')
        drive.mount.side_effect=None
        assert 'No saved error' in attempt(mode='diagnose')
        assert not root.exists()
        L.store(root/'budget.json',dict(schema=1,spent=dict(calibration=2.75,resolution=1.68,search=0.,validation=0.),adjustment=0.,sessions=[]))
        L.store(folder/'run.json',dict(id='mismatch'))
        attempt('Different solver')
        L.store(folder/'run.json',dict(id='bd2873e817e6f7ba32741980ff6128bf9386b97c4333c88c442bd98a821c9e86'))
        smoke.side_effect=RuntimeError('GPU kernel error')
        attempt('GPU kernel error')
        assert L.load(folder/'last_error.json')['phase']=='GPU startup check'
        assert L.load(root/'budget.json')['sessions'][-1]['finalized']
        def snapshot():return {p:p.read_bytes() for p in root.rglob('*') if p.is_file()}
        before=snapshot()
        assert 'GPU kernel error' in attempt(mode='diagnose')
        assert before==snapshot()
        smoke.side_effect=None
        solve.side_effect=KeyboardInterrupt('manual stop')
        attempt('manual stop')
        solve.side_effect=OSError('simulation error')
        with patch.object(L,'store',side_effect=[None,OSError('log failed')]):
            assert 'log failed' in attempt('simulation error')
        solve.side_effect=None
        drive.flush_and_unmount.side_effect=OSError('could not flush')
        attempt('could not flush')
        drive.flush_and_unmount.side_effect=None
        assert 'still attached' in attempt(auto=False)
        assert 'Selected sequence finished' in attempt(expect_release=True)
        def cutoff(name,ops,meter,*args):
            meter.stop=time.monotonic()+100
            meter.guard(195)
        solve.side_effect=cutoff
        assert 'Budget cutoff' in attempt(auto=False,expect_release=True)
        print('PASS • settings, mount, manifest, GPU failure, read-only diagnosis, manual interrupt, log failure, flush failure, optional release and budget cutoff')
if __name__=='__main__':tests()
