import unittest
from image_lab import render, box_blur, median_cut_palette, contrast, luminance, sobel_stats, run
class T(unittest.TestCase):
    def test_bg_only(self):
        img=render({"width":8,"height":6,"background":[10,20,30]})
        self.assertTrue(all(p==[10,20,30] for row in img for p in row))
    def test_rect(self):
        img=render({"width":8,"height":6,"background":[0,0,0],"shapes":[{"type":"rect","x":2,"y":1,"w":3,"h":2,"color":[255,0,0]}]})
        self.assertEqual(img[1][2],[255,0,0]); self.assertEqual(img[0][0],[0,0,0])
    def test_circle_center(self):
        img=render({"width":11,"height":11,"background":[0,0,0],"shapes":[{"type":"circle","cx":5,"cy":5,"r":2,"color":[0,255,0]}]})
        self.assertEqual(img[5][5],[0,255,0]); self.assertEqual(img[0][0],[0,0,0])
    def test_noise_deterministic(self):
        c={"width":8,"height":8,"noise":10,"seed":42}
        self.assertEqual(render(c),render(c))
        c2=dict(c,seed=43); self.assertNotEqual(render(c),render(c2))
    def test_noise_zero_no_change(self):
        img=render({"width":4,"height":4,"background":[100,100,100],"noise":0,"seed":9})
        self.assertTrue(all(p==[100,100,100] for row in img for p in row))
    def test_blur_reduces_edge(self):
        cfg={"width":16,"height":16,"background":[0,0,0],"shapes":[{"type":"rect","x":8,"y":0,"w":8,"h":16,"color":[255,255,255]}]}
        img=render(cfg); blurred=box_blur(img,1)
        self.assertLess(sobel_stats(blurred)["edge_max"], sobel_stats(img)["edge_max"])
    def test_blur_zero_identity(self):
        img=render({"width":6,"height":6,"background":[5,6,7]}); self.assertEqual(box_blur(img,0),img)
    def test_palette_two_colors(self):
        cfg={"width":16,"height":8,"background":[0,0,0],"shapes":[{"type":"rect","x":8,"y":0,"w":8,"h":8,"color":[255,255,255]}]}
        pal=median_cut_palette(render(cfg),2)
        self.assertEqual(len(pal),2); self.assertAlmostEqual(sum(e["share"] for e in pal),1.0,places=3)
        cols=sorted(tuple(e["color"]) for e in pal); self.assertEqual(cols[0],(0,0,0))
    def test_palette_single_color(self):
        pal=median_cut_palette(render({"width":6,"height":6,"background":[9,9,9]}),5)
        self.assertEqual(pal[0]["share"],1.0)
    def test_contrast_black_white(self): self.assertAlmostEqual(contrast([0,0,0],[255,255,255]),21.0,places=2)
    def test_contrast_same(self): self.assertAlmostEqual(contrast([10,20,30],[10,20,30]),1.0,places=3)
    def test_luminance_bounds(self): self.assertEqual(luminance([0,0,0]),0.0); self.assertAlmostEqual(luminance([255,255,255]),1.0,places=6)
    def test_unknown_shape(self):
        with self.assertRaises(ValueError): render({"width":8,"height":8,"shapes":[{"type":"star"}]})
    def test_size_limit(self):
        with self.assertRaises(ValueError): render({"width":300,"height":8})
    def test_run_outputs(self):
        import tempfile, os, json
        with tempfile.TemporaryDirectory() as d:
            rep=run({"width":16,"height":12,"background":[200,200,200]}, os.path.join(d,"o"))
            self.assertEqual(rep["pixels"],192)
            self.assertTrue(os.path.exists(os.path.join(d,"o.ppm")))
            self.assertTrue(os.path.exists(os.path.join(d,"o.svg")))
            self.assertTrue(os.path.exists(os.path.join(d,"o-report.json")))
if __name__=="__main__": unittest.main()
