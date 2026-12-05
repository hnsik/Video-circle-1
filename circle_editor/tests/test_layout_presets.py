import tempfile
import unittest
from pathlib import Path
from circle_editor.app.modules.circle_maze.layout_presets import layouts,edit_geometry
from circle_editor.app.modules.circle_maze.presets import encode,decode
from circle_editor.app.controller import Controller
from circle_editor.app.modules.circle_maze.controller import MazeController
class LayoutPresetsTests(unittest.TestCase):
    def test_four_visible_sizes_roundtrip(self):
        presets=layouts();self.assertEqual(len(presets),4)
        self.assertEqual(len({c['width'] for _,c in presets}),4)
        for _,c in presets:
            self.assertGreater(c['rings'][0]['thickness']*540*c['width'],15)
            self.assertEqual(decode(encode(c)),c)
    def test_simple_geometry_retains_style_and_physics(self):
        c=layouts()[1][1];scale=540*c['width']
        new=edit_geometry(c,5,19,29)
        self.assertAlmostEqual(new['rings'][0]['thickness']*scale,19)
        r=new['rings'];self.assertAlmostEqual((r[1]['radius']-r[0]['radius']-r[0]['thickness'])*scale,29)
        self.assertEqual(r[0]['fill'],c['rings'][0]['fill'])
        self.assertEqual(new['balls'][0]['impactBoost'],c['balls'][0]['impactBoost'])
        with self.assertRaises(ValueError):edit_geometry(c,30,30,50)
    def test_seed_and_apply_preserve_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            host=Controller(Path(tmp));maze=MazeController(host)
            try:
                for name,_ in layouts():self.assertIn(name,maze.names)
                host.s['maze']['opacity']=.7
                for i in range(4):
                    maze.applyLayout(i)
                    self.assertEqual(maze.config['opacity'],.7)
                    self.assertLessEqual(maze.config['y']+maze.config['width']*9/16,1.)
            finally:host.close()
