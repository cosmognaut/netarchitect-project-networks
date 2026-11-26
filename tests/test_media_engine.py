"""Unit tests for L1/L2 Physical Media Engine, boundary checks, and optical budgets."""

import unittest

from netarchitect.exceptions import InvalidParameterError, PhysicalDistanceViolationError
from netarchitect.media_engine import evaluate_link
from netarchitect.models import LinkSpec


class TestMediaEngine(unittest.TestCase):
    def test_copper_at_exact_100m_boundary_succeeds(self):
        link = LinkSpec(name="Desk_100m", role="access", distance_m=100.0, requested_media="copper", poe_required=True)
        decision = evaluate_link(link)
        self.assertIn("Cat6a", decision.media_type)
        self.assertIn("10GBASE-T", decision.transceiver)
        self.assertIn("802.3an", decision.justification)
        self.assertIsNotNone(decision.poe_standard)

    def test_copper_above_100m_raises_distance_violation(self):
        link = LinkSpec(name="Bad_Copper_101m", role="access", distance_m=100.1, requested_media="copper")
        with self.assertRaises(PhysicalDistanceViolationError) as ctx:
            evaluate_link(link)
        self.assertIn("attenuation", str(ctx.exception).lower())
        self.assertEqual(ctx.exception.max_supported_m, 100.0)

    def test_mmf_above_400m_raises_distance_violation(self):
        link = LinkSpec(name="Bad_MMF_450m", role="backbone", distance_m=450.0, requested_media="mmf")
        with self.assertRaises(PhysicalDistanceViolationError) as ctx:
            evaluate_link(link)
        self.assertIn("400m", str(ctx.exception))

    def test_auto_101m_to_400m_selects_om4_mmf(self):
        for dist in (101.0, 250.0, 400.0):
            decision = evaluate_link(LinkSpec(name=f"BB_{dist}", role="backbone", distance_m=dist))
            self.assertIn("OM4", decision.media_type)
            self.assertIn("10GBASE-SR", decision.transceiver)
            self.assertIn("850nm", decision.justification)
            self.assertGreater(decision.optical_budget.margin_db, 0)

    def test_auto_401m_to_10km_selects_os2_lr(self):
        decision = evaluate_link(LinkSpec(name="Campus_Long", role="man_uplink", distance_m=5_000.0))
        self.assertIn("OS2", decision.media_type)
        self.assertIn("10GBASE-LR", decision.transceiver)
        self.assertEqual(decision.optical_budget.wavelength_nm, 1310)
        self.assertGreater(decision.optical_budget.margin_db, 0)

    def test_metro_man_34km_selects_er_with_positive_margin(self):
        decision = evaluate_link(LinkSpec(name="Metro_DR_34km", role="man_uplink", distance_m=34_000.0))
        self.assertIn("OS2", decision.media_type)
        self.assertIn("10GBASE-ER", decision.transceiver)
        self.assertEqual(decision.optical_budget.wavelength_nm, 1550)
        self.assertGreater(decision.optical_budget.margin_db, 0)

    def test_global_wan_over_80km_selects_carrier_wan_ipsec(self):
        decision = evaluate_link(LinkSpec(name="Delhi_Mumbai", role="wan_uplink", distance_m=1_400_000.0))
        self.assertIn("IPsec", decision.transceiver)
        self.assertIn("OS2", decision.media_type)

    def test_non_positive_distance_raises_invalid_parameter(self):
        with self.assertRaises(InvalidParameterError):
            evaluate_link(LinkSpec(name="Zero", role="access", distance_m=0.0))


if __name__ == "__main__":
    unittest.main()
