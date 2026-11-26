"""Unit tests for all 3 preset profiles and L3 routing/explainability decisions."""

import unittest

from netarchitect.engine import NetArchitectEngine
from netarchitect.presets import get_preset, list_presets


class TestRoutingAndPresets(unittest.TestCase):
    def setUp(self):
        self.engine = NetArchitectEngine()

    def test_all_three_presets_execute_cleanly(self):
        self.assertEqual(set(list_presets()), {"campus_lan", "metro_man", "global_wan"})
        for pid in list_presets():
            plan = self.engine.plan(get_preset(pid))
            self.assertTrue(plan.vlsm_plan.overlap_verified)
            self.assertGreater(len(plan.rationale_log), 5)
            self.assertGreater(len(plan.cisco_ios_config), 200)

    def test_profile1_campus_lan_uses_single_area_ospf(self):
        plan = self.engine.plan(get_preset("campus_lan"))
        self.assertEqual(plan.routing_decision.ospf_mode, "single_area")
        self.assertFalse(plan.routing_decision.bgp_enabled)
        self.assertIn("Area 0", plan.routing_decision.l3_routing_protocol)

    def test_profile2_metro_man_uses_os2_smf_and_sub5ms_qos(self):
        plan = self.engine.plan(get_preset("metro_man"))
        self.assertIsNotNone(plan.routing_decision.qos_profile)
        self.assertIn("DSCP EF", plan.routing_decision.qos_profile)
        self.assertTrue(any("OS2" in md.media_type for md in plan.media_decisions))

    def test_profile3_global_wan_uses_multi_area_ospf_ebgp_and_ipsec(self):
        plan = self.engine.plan(get_preset("global_wan"))
        self.assertEqual(plan.routing_decision.ospf_mode, "multi_area")
        self.assertTrue(plan.routing_decision.bgp_enabled)
        self.assertTrue(plan.routing_decision.route_summarization)
        self.assertTrue(plan.routing_decision.ipsec_vpn_enabled)


if __name__ == "__main__":
    unittest.main()
