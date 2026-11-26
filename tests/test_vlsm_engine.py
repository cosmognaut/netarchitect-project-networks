"""Unit tests for pure bitwise VLSM allocator, wildcard masks, and exhaustion boundaries."""

import unittest

from netarchitect.exceptions import AddressSpaceExhaustionError, InvalidParameterError
from netarchitect.models import SubnetRequest
from netarchitect.vlsm_engine import (
    allocate_vlsm,
    int_to_ip,
    ip_to_int,
    prefix_to_mask_int,
    prefix_to_wildcard_int,
    verify_no_overlaps,
)


class TestVLSMEngine(unittest.TestCase):
    def test_wildcard_masks_across_edge_prefixes(self):
        expected = {
            8: ("255.0.0.0", "0.255.255.255"),
            16: ("255.255.0.0", "0.0.255.255"),
            20: ("255.255.240.0", "0.0.15.255"),
            23: ("255.255.254.0", "0.0.1.255"),
            24: ("255.255.255.0", "0.0.0.255"),
            26: ("255.255.255.192", "0.0.0.63"),
            28: ("255.255.255.240", "0.0.0.15"),
            30: ("255.255.255.252", "0.0.0.3"),
            32: ("255.255.255.255", "0.0.0.0"),
        }
        for prefix, (exp_mask, exp_wc) in expected.items():
            mask_int = prefix_to_mask_int(prefix)
            wc_int = prefix_to_wildcard_int(prefix)
            self.assertGreaterEqual(wc_int, 0, "Wildcard integer must be unsigned (>= 0)")
            self.assertEqual(int_to_ip(mask_int), exp_mask)
            self.assertEqual(int_to_ip(wc_int), exp_wc)
            self.assertEqual(mask_int ^ wc_int, 0xFFFFFFFF)

    def test_unsorted_inputs_produce_aligned_non_overlapping_subnets(self):
        requests = [
            SubnetRequest(name="P2P_Link", vlan_id=10, hosts_required=2),
            SubnetRequest(name="Large_Floor", vlan_id=20, hosts_required=500),
            SubnetRequest(name="Medium_Lab", vlan_id=30, hosts_required=60),
            SubnetRequest(name="Small_Mgmt", vlan_id=40, hosts_required=12),
        ]
        plan = allocate_vlsm("10.10.0.0/22", requests)
        self.assertTrue(plan.overlap_verified)
        self.assertTrue(verify_no_overlaps(plan.allocations))
        # Verify largest-first descending allocation order
        prefixes = [a.prefix_length for a in plan.allocations]
        self.assertEqual(prefixes, [23, 26, 28, 30])
        # Verify bitwise alignment: network_int % block_size == 0
        for alloc in plan.allocations:
            self.assertEqual(alloc.network_int % alloc.block_size, 0)
            self.assertEqual(alloc.broadcast_int, alloc.network_int + alloc.block_size - 1)

    def test_exact_fit_address_space_succeeds(self):
        requests = [
            SubnetRequest(name="Half_A", vlan_id=10, hosts_required=120),
            SubnetRequest(name="Half_B", vlan_id=20, hosts_required=120),
        ]
        plan = allocate_vlsm("192.168.10.0/24", requests)
        self.assertEqual(plan.allocated_addresses, 256)
        self.assertEqual(plan.remaining_addresses, 0)
        self.assertTrue(plan.overlap_verified)

    def test_address_space_exhaustion_raises_error(self):
        requests = [
            SubnetRequest(name="Half_A", vlan_id=10, hosts_required=120),
            SubnetRequest(name="Half_B", vlan_id=20, hosts_required=120),
            SubnetRequest(name="Overflow_P2P", vlan_id=30, hosts_required=2),
        ]
        with self.assertRaises(AddressSpaceExhaustionError) as ctx:
            allocate_vlsm("192.168.10.0/24", requests)
        self.assertEqual(ctx.exception.total_available_addresses, 256)
        self.assertGreater(ctx.exception.total_required_addresses, 256)

    def test_duplicate_vlan_raises_invalid_parameter(self):
        requests = [
            SubnetRequest(name="A", vlan_id=10, hosts_required=10),
            SubnetRequest(name="B", vlan_id=10, hosts_required=10),
        ]
        with self.assertRaises(InvalidParameterError):
            allocate_vlsm("10.0.0.0/24", requests)

    def test_ip_roundtrip(self):
        for ip in ("0.0.0.0", "10.20.30.40", "172.16.255.1", "255.255.255.255"):
            self.assertEqual(int_to_ip(ip_to_int(ip)), ip)


if __name__ == "__main__":
    unittest.main()
