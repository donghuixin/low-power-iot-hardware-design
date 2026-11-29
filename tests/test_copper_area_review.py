"""Synthetic 2-D artwork and plated connections for copper_area_review."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
try:
    from shapely import union_all
    from shapely.geometry import Polygon, box, mapping
except ImportError:
    raise unittest.SkipTest("copper area review uses Shapely 2")
from copper_area_review import audit


def pin(net, x, y, layer="L1", ref=None):
    return dict(layer=layer, ref=ref or net, net=net, at_mm=[x, y])


def board(planes, terminals, links=()):
    return {"rules": {"power_neck_mm": {"V": 0.50}, "fab_min_gap_mm": 0.12,
                      "power_gap_mm": 0.25, "power_ground_gap_mm": 0.40, "ground_nets": ["GND"]},
            "layers": {n: [mapping(o) for o in g] for n, g in planes.items()},
            "terminals": terminals, "plated_links": links}


def issues(b):
    return audit(b)["findings"]


class AreaReview(unittest.TestCase):
    def test_hourglass(self):
        shape = union_all([box(0, 0, 2, 2), box(2, .95, 4, 1.05), box(4, 0, 6, 2)])
        results = issues(board({"L1": [shape]}, [pin("V", 1, 1), pin("V", 5, 1)]))
        neck, = [x for x in results if x["rule"] == "power-neck-review"]
        self.assertEqual(len(neck["separated_core_points_mm"]), 2)

    def test_solid_taper(self):
        taper = Polygon([(0, -1), (2, -1), (4, -.4), (6, -.4), (6,.4), (4,.4), (2,1), (0,1)])
        self.assertEqual(issues(board({"L1": [taper]}, [pin("V", 1, 0), pin("V", 5, 0)])), [])

    def test_dead_end_branch(self):
        g = union_all([box(0, 0, 2, 4), box(1.9, .95, 6, 1.05)])
        b = board({"L1":[g]}, [pin("V", 1, 2)])
        tail, = [d for d in issues(b) if d["rule"] == "narrow-extension-review"]
        self.assertTrue(tail["single_ended_without_contact"])
        b["terminals"].append(pin("V", 5, 1, ref="TP5"))
        tail, = [d for d in issues(b) if d["rule"] == "narrow-extension-review"]
        self.assertEqual(tail["branch_contacts"], ["TP5"])
        self.assertFalse(tail["single_ended_without_contact"])

    def test_via_only_cluster_is_floating(self):
        p = box(0,0,1,1)
        via = dict(ref="PTH1", contacts=[pin("", .5, .5, layer) for layer in ["L1","L2"]])
        b = board({"L1":[p, box(3,3,4,4)], "L2":[p]}, [pin("V", 3.5, 3.5)], [via])
        results = issues(b)
        self.assertEqual([r["rule"] for r in results], ["floating-copper"])
        self.assertEqual(results[0]["layer_pieces"], 2)
        b["terminals"].append(pin("S", .5,.5, "L2"))
        self.assertEqual(issues(b), [])

    def test_cross_layer_open_and_short(self):
        p = box(0,0,1,1)
        v = pin("V",.25,.25)
        b = board({"L1":[p],"L2":[p]},[v,pin("V",.75,.75,"L2")])
        self.assertIn("open", {x["rule"] for x in issues(b)})
        b["plated_links"] = [dict(ref="PTH1", contacts=[pin("",.5,.5,l) for l in ["L1","L2"]])]
        self.assertEqual(issues(b), [])
        b["terminals"].append(pin("OTHER",.5,.6,"L2"))
        self.assertIn("short", {x["rule"] for x in issues(b)})

    def test_power_ground_and_fab_gap(self):
        def clearance(gap, net):
            return issues(board({"L1":[box(0,0,2,2),box(2+gap,0,4,2)]},
                                [pin("V",1,1),pin(net,3,1)]))
        self.assertEqual(clearance(.25, "S"), [])
        self.assertEqual(clearance(.3, "GND")[0]["target_mm"], .4)
        self.assertEqual(clearance(.08, "GND")[0]["rule"], "fab-gap")
        self.assertEqual(clearance(.4, "GND"), [])

    def test_two_close_locations_on_same_pair(self):
        signal = union_all([box(0.1,1.2,.5,2),box(3,1.2,3.5,2),box(.2,1.9,3.5,2)])
        b = board({"L1":[box(0, 0, 4, 1),signal]}, [pin("V",1,.5),pin("S",1,1.95)])
        self.assertEqual(sum(r["rule"]=="power-gap" for r in issues(b)), 2)

    def test_void_and_unresolved_anchor(self):
        ring = box(0,0,6,6).difference(box(1,1,5,5))
        b = board({"L1":[ring, box(2,2,4,4)]},[pin("V",.5,1),pin("S",3,3)])
        self.assertEqual(issues(b), [])
        b["terminals"].append(pin("S",1.5,1.5))
        self.assertIn("unresolved-contact", {x["rule"] for x in issues(b)})

    def test_missing_power_net_and_invalid_input(self):
        b = board({"L1":[box(0,0,2,2)]},[pin("S",1,1)])
        self.assertEqual(issues(b)[0]["rule"], "unresolved-power-net")
        b["rules"]["fab_min_gap_mm"] = .50
        with self.assertRaises(ValueError):
            issues(b)
