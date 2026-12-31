"""Exercise the report, compulsory operator check and interrupted/resumed run."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import json
import unittest
from unittest.mock import patch

import driver
from store517 import put, Writer
from test_metrics import arm


class Journal(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.lease = self.enterContext(Writer(self.root))

    def test_operator_gate(self):
        path = self.root/'preflight'
        (path/'blood').mkdir(parents=True)
        frames = [dict(step=i, cells=100, directed_faces=500) for i in (4,8)]
        put(path/'prepared.json', dict(aircraft='G025',frames=frames))
        for f in frames:
            f.update(relative_l2=[1.e-11]*7, max_abs=1.e-6)
        b = dict(status='PASS', precision='FP64', blood='0.0.28', fields=list(range(7)),frames=frames)
        def verify():
            (path/'blood/blood.json').write_text(json.dumps(b))
            return driver.verify(self.root,'pair')
        for field, bad in [('step',5), ('max_abs',2.e-5), ('relative_l2',[3.e-9]*7)]:
            with patch.dict(frames[0], {field:bad}):
                with self.assertRaises(RuntimeError):
                    verify()
                self.assertFalse((path/'gate.json').exists())
        self.assertEqual(verify(),verify())

    def test_resume(self):
        def run():
            driver.measure(SimpleNamespace(info={}), self.root, self.lease, 'full', {}, 'version')
        order = []
        def evaluate(rt, scratch, dest, design, experimental, exclude, lease):
            idx = exclude.index(design['id'])
            order.append((idx, experimental))
            self.assertEqual(len(exclude), 4)
            if len(order) == 5:
                raise InterruptedError()
            result = arm(design['id'], points=40.-idx*2, seconds=40. if experimental else 100.)
            result["row"]["status"] = "TRIM"
            return result
        def report():
            return json.loads((self.root/'report.json').read_text())
        with patch.object(driver.airframe,'evaluation',side_effect=evaluate), patch('builtins.print'):
            with self.assertRaises(InterruptedError):
                run()
            self.assertFalse(report()['complete'])
            self.assertIsNone(report()['comparison']['qualified_speedup'])
            self.assertEqual(report()['comparison']['decision'],'IN PROGRESS')
            run()
            self.assertTrue(report()['complete'])
            self.assertEqual(report()['comparison']['qualified_speedup'],2.5)
            self.assertEqual(order,[(0,False),(0,True),(1,True),(1,False),(2,False),
                                    (2,False),(2,True),(3,True),(3,False)])
            run()
            self.assertEqual(len(order),9)
            with self.assertRaises(RuntimeError):
                driver.measure(SimpleNamespace(info={}),self.root,self.lease,'pair',{},'changed')
