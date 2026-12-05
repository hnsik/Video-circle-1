import unittest
import math
from test_maze_physics import single
from circle_editor.app.modules.circle_maze.physics_engine import Simulation
from circle_editor.app.modules.circle_maze.models import validate

class ImpactBoostTests(unittest.TestCase):
    def bounce(self,boost,limit=1.8):
        c=single();c['rings'][0]['angle']=90
        c['balls'][0].update(impactBoost=boost,maxSpeed=limit)
        sim=Simulation(c);b=sim.balls[0];b.update(x=.27,y=0,vx=.4,vy=0)
        sim._walls(b,.26,0,1.)
        return sim,b
    def test_boost_and_speed_cap(self):
        sim,b=self.bounce(.5)
        self.assertAlmostEqual(b['vx'],-.84)
        self.assertIsNone(sim.rings[0]['fadeAt']);self.assertFalse(sim.events)
        _,b=self.bounce(2,.6);self.assertAlmostEqual(math.hypot(b['vx'],b['vy']),.6)
    def test_zero_boost_and_no_impulse_while_leaving(self):
        sim,b=self.bounce(0);self.assertAlmostEqual(b['vx'],-.34)
        b.update(x=.27,vx=-.4);sim._walls(b,.27,0,2.)
        self.assertAlmostEqual(b['vx'],-.4)
    def test_old_preset_receives_default(self):
        c=single();c['balls'][0].pop('impactBoost')
        self.assertEqual(validate(c)['balls'][0]['impactBoost'],.5)
