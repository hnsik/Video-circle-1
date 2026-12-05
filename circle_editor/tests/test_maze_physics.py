import copy
import math
import unittest
from circle_editor.app.modules.circle_maze.models import default_config,validate,generate,variation
from circle_editor.app.modules.circle_maze.physics_engine import Simulation
from circle_editor.app.modules.circle_maze.geometry import contact

def single():
    c=default_config();c["rings"]=c["rings"][:1]
    c.update(mode="physical",gravity=0.,drag=0.)
    c["rings"][0].update(angle=0.,omega=0.,gap=65.)
    c["balls"][0].update(x=0.,y=0.,vx=.4,vy=0.,pulse=0.,trail=0.)
    return c

class MazePhysicsTests(unittest.TestCase):
    def test_collision_does_not_destroy_ring(self):
        c=single();c["rings"][0]["angle"]=90.
        sim=Simulation(c);sim.state_at(3.)
        self.assertEqual(len(sim.events),0)
        self.assertIsNone(sim.rings[0]["fadeAt"])
        self.assertLess(math.hypot(sim.balls[0]["x"],sim.balls[0]["y"]),.30)
    def test_full_passage_before_fade(self):
        c=single();sim=Simulation(c);sim.state_at(.70)
        self.assertEqual(len(sim.events),0)
        self.assertIsNone(sim.rings[0]["fadeAt"])
        sim.state_at(.86)
        self.assertEqual(len(sim.events),1)
        e=sim.events[0];r=c["rings"][0]
        self.assertEqual(e["type"],"RING_PASSED")
        self.assertGreater(math.hypot(e["x"],e["y"])-e["radius"],r["radius"]+r["thickness"]/2)
        self.assertAlmostEqual(e["time"],sim.rings[0]["fadeAt"])
        sim.state_at(1.)
        self.assertEqual(len(sim.events),1)
    def test_touch_hole_then_return_never_passes(self):
        c=single();c["balls"][0].update(x=.25,vx=.1)
        sim=Simulation(c);sim.state_at(.4)
        self.assertEqual(len(sim.events),0)
        sim.balls[0]["vx"]=-.3
        sim.state_at(.9)
        self.assertEqual(len(sim.events),0)
    def test_high_speed_no_tunnelling(self):
        for omega in [0.,180.,-180.]:
            c=single();c["rings"][0].update(angle=180.,omega=omega,gap=30.)
            c["balls"][0].update(vx=4.,maxSpeed=4.,radius=.01)
            sim=Simulation(c)
            for i in range(1,13):
                sim.state_at(i/120)
                self.assertLess(math.hypot(sim.balls[0]["x"],sim.balls[0]["y"]),.30)
            self.assertEqual(len(sim.events),0)
    def test_rotating_surface_transfers_velocity(self):
        c=single();c["rings"][0].update(angle=180.,omega=120.)
        c["balls"][0].update(x=.26,vx=.7,friction=1.)
        sim=Simulation(c);sim.state_at(.03)
        self.assertGreater(abs(sim.balls[0]["vy"]),.01)
    def test_flat_and_round_endpoints(self):
        c=single();r=c["rings"][0];angle=math.radians(r["gap"]/2)
        x=.30*math.cos(angle);y=.30*math.sin(angle)
        self.assertIsNotNone(contact(x,y,.027,r,0.,0.,0.))
        r["rounded"]=False
        self.assertIsNotNone(contact(x,y,.027,r,0.,0.,0.))
    def test_invalid_geometry_and_generation_limits(self):
        c=single();c["rings"][0]["gap"]=4.
        self.assertRaises(ValueError,validate,c)
        c=generate(default_config(),30,.30,.90,.005,20)
        self.assertEqual(len(c["rings"]),30);self.assertEqual(len(c["balls"]),20)
        c["balls"][1].update(x=c["balls"][0]["x"],y=c["balls"][0]["y"])
        self.assertRaises(ValueError,validate,c)
    def test_all_balls_rule(self):
        c=generate(default_config(),1,.30,.30,.012,2)
        c.update(passRule="all",mode="controlled",gravity=0.)
        sim=Simulation(c);saw_partial=False
        for i in range(1,360):
            sim.state_at(i/60)
            if len(sim.events)==1:
                saw_partial=True;self.assertIsNone(sim.rings[0]["fadeAt"])
            if len(sim.events)>=2:break
        self.assertTrue(saw_partial)
        self.assertEqual({e["ball"] for e in sim.events},{0,1})
        self.assertIsNotNone(sim.rings[0]["fadeAt"])
    def test_ball_collision_exchange(self):
        c=generate(single(),1,.6,.6,.012,2);c.update(mode="physical",gravity=0.,drag=0.)
        c["balls"][0].update(x=-.06,y=0.,vx=.3,vy=0.,restitution=1.)
        c["balls"][1].update(x=.06,y=0.,vx=-.3,vy=0.,restitution=1.)
        sim=Simulation(c);sim.state_at(.2)
        self.assertLess(sim.balls[0]["vx"],0);self.assertGreater(sim.balls[1]["vx"],0)
    def test_deterministic_seeking_and_memory_bound(self):
        c=default_config();a=Simulation(c);b=Simulation(c)
        p=a.state_at(7.123)
        a.state_at(11);q=a.state_at(7.123);r=b.state_at(7.123)
        self.assertEqual(p,q);self.assertEqual(q,r)
        a.state_at(180)
        self.assertLessEqual(len(a.checkpoints),25)
        self.assertLessEqual(len(a.events),2048)
        self.assertTrue(all(len(ball["trail"])<=241 for ball in a.balls))
    def test_controlled_cycles_and_distinct_variants(self):
        c=default_config();s=Simulation(c);s.state_at(35)
        self.assertGreaterEqual(s.cycle,2)
        self.assertEqual(variation(c,0),variation(c,5))
        c["batch"]="custom";c["randomize"]=["rotation"]
        a,b=variation(c,0),variation(c,1)
        self.assertNotEqual(a["seed"],b["seed"])
        self.assertEqual(a["balls"],c["balls"])
        self.assertNotEqual(a["rings"],b["rings"])
        for i in range(20):
            validate(variation(dict(c,batch="random"),i))


class RandomizationIsolationTests(unittest.TestCase):
    def test_population_keeps_ring_styles_and_geometry(self):
        c=default_config();c.update(batch="custom",randomize=["ballCount"])
        c["rings"][0]["fill"]["stops"][0]["color"]="#123456"
        for i in range(10):
            result=variation(c,i)
            self.assertEqual(result["rings"],c["rings"])
    def test_ring_count_keeps_balls_and_unselected_physics(self):
        c=default_config();c.update(batch="custom",randomize=["count"])
        for i in range(10):
            result=variation(c,i)
            self.assertEqual(result["balls"],c["balls"])
            self.assertEqual(result["gravity"],c["gravity"])
