"""Unit tests for Cisco IOS configuration hygiene and Web API handlers."""

import unittest

from netarchitect.engine import NetArchitectEngine
from netarchitect.presets import get_preset
from netarchitect.server import handle_api_plan, handle_api_presets


class TestConfigAndAPI(unittest.TestCase):
    def setUp(self):
        self.engine = NetArchitectEngine()

    def test_no_unconstrained_trunk_allowed_vlan_all(self):
        for pid in ("campus_lan", "metro_man", "global_wan"):
            cfg = self.engine.plan(get_preset(pid)).cisco_ios_config
            self.assertNotIn("allowed vlan all", cfg.lower())
            self.assertIn("switchport trunk allowed vlan", cfg)
            self.assertIn("switchport nonegotiate", cfg)

    def test_bpduguard_enabled_on_access_ports(self):
        cfg = self.engine.plan(get_preset("campus_lan")).cisco_ios_config
        self.assertIn("spanning-tree portfast bpduguard default", cfg)
        self.assertIn("spanning-tree bpduguard enable", cfg)

    def test_global_wan_contains_ipsec_and_bgp_aggregation(self):
        cfg = self.engine.plan(get_preset("global_wan")).cisco_ios_config
        self.assertIn("crypto ikev2 proposal", cfg)
        self.assertIn("router bgp", cfg)
        self.assertIn("aggregate-address", cfg)

    def test_api_presets_and_plan_endpoints(self):
        status, presets = handle_api_presets()
        self.assertEqual(status, 200)
        self.assertIn("campus_lan", presets)

        status, plan = handle_api_plan(presets["metro_man"])
        self.assertEqual(status, 200)
        self.assertTrue(plan["vlsm_plan"]["overlap_verified"])

        # Trigger PhysicalDistanceViolationError via API
        bad_payload = presets["campus_lan"]
        bad_payload["links"][0]["requested_media"] = "copper"
        bad_payload["links"][0]["distance_m"] = 250
        err_status, err_body = handle_api_plan(bad_payload)
        self.assertEqual(err_status, 422)
        self.assertEqual(err_body["error_type"], "PhysicalDistanceViolationError")


if __name__ == "__main__":
    unittest.main()
