import unittest
from screen import wing,pod,fits,q
class Checks(unittest.TestCase):
    def test_reference(self):
        result=wing(190,0,.706837075*q*.405,48)
        self.assertAlmostEqual(result['alpha_deg'],6,places=3)
        self.assertAlmostEqual(result['wing_N']/(q*.405),.03229391,places=5)
    def test_fit(self):
        self.assertTrue(fits(92,81,3,220,250,12))
        self.assertFalse(fits(50,81,3,220,250,12))
        self.assertTrue(fits(103,81,4,137,167,14.8))
        self.assertFalse(fits(103,81,4,137,167,15))
    def test_area(self):
        args=92,81,3,220,250
        self.assertLess(abs(pod(*args)['wet_m2']/pod(*args,res=128)['wet_m2']-1),.001)
    def test_resolution(self):
        for twist in [0,-2]:
            self.assertLess(abs(wing(190,twist)['wing_N']/wing(190,twist,N=24)['wing_N']-1),.001)
