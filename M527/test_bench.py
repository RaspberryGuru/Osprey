"""Local tests. No WebGPU or Blood toolchain required."""
from pathlib import Path
import tempfile
import unittest
import json, struct
import numpy as np
import bench
from serve import packet


def row(i):
    return dict(kind='hybrid',step=i,loads=bench.FOAM[i-1,4:8].tolist(),
                profile=dict(gp=dict(relative_l2=1.e-7),gu=dict(relative_l2=1.e-7)),
                pressure=dict(converged=True))


class Checks(unittest.TestCase):
    def test_wave(self):
        rows=[row(i) for i in range(1,321)]
        passed=bench.audit(rows,True)
        self.assertEqual(passed['status'],'SCREEN_PASS')
        np.testing.assert_allclose(passed['delta'],[.00017638,-.00038847,-.00011939,-.0000096],atol=1.e-7)
        rows[241]['pressure']['converged']=False
        self.assertEqual(bench.audit(rows,True)['status'],'HOLD')
        rows[241]=row(242)
        rows[-1]['loads'][2]+=0.5
        self.assertEqual(bench.audit(rows,True)['status'],'HOLD')
        with self.assertRaises(ValueError):bench.audit(rows[1:],True)

    def test_sample(self):
        rows=[row(i) for i in [1,2,3,4,241,242,243,244]]
        self.assertEqual(bench.audit(rows,False)['status'],'SAMPLE_OK')
        with self.assertRaises(ValueError):bench.audit(rows,True)
        rows[1]['profile']['gp']['relative_l2']=.001
        self.assertEqual(bench.audit(rows,False)['status'],'HOLD')

    def test_data(self):
        with tempfile.TemporaryDirectory() as root:
            bench.unpack(root)
            self.assertTrue((Path(root)/'case/0/U').is_file())
            with np.load('data/late.npz',allow_pickle=False) as z:
                self.assertEqual(z['u'].size,3*z['p'].size)
                self.assertEqual(z['phi'].size,1418151)
                for key in z:
                    self.assertEqual(z[key].dtype,np.float32)
                    self.assertTrue(np.isfinite(z[key]).all())

    def test_packet(self):
        payload=dict(u=np.arange(9,dtype=np.float32),i=np.arange(7,dtype=np.int32))
        raw=b''.join(packet(dict(seq=4),payload))
        n,=struct.unpack('<I',raw[:4])
        self.assertEqual(n%4,0)
        self.assertEqual(json.loads(raw[4:n+4])['arrays'],{'u':[9,'f'],'i':[7,'i']})
        self.assertEqual(raw[n+4:],payload['u'].tobytes()+payload['i'].tobytes())
        with self.assertRaises(ValueError):packet({},dict(d=np.zeros(5)))


if __name__=='__main__':unittest.main()
