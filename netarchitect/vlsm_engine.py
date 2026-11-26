"""Pure Bitwise IPv4 VLSM Subnet Allocator & Wildcard Mask Engine.

Implements RFC 4632 (CIDR) and RFC 1878 (VLSM) using explicit unsigned 32-bit
bitwise operations without delegating core allocation math to external libraries.
"""

from __future__ import annotations

import math
from typing import List, Tuple

from .exceptions import AddressSpaceExhaustionError, InvalidParameterError
from .models import SubnetAllocation, SubnetRequest, VLSMPlan

UINT32_MASK = 0xFFFFFFFF


def ip_to_int(ip_str: str) -> int:
    """Convert dotted-decimal IPv4 string to an unsigned 32-bit integer."""
    parts = ip_str.strip().split(".")
    if len(parts) != 4:
        raise InvalidParameterError(f"Invalid IPv4 address '{ip_str}': must have 4 octets.")
    value = 0
    for part in parts:
        if not part.isdigit():
            raise InvalidParameterError(f"Invalid IPv4 octet '{part}' in '{ip_str}'.")
        octet = int(part)
        if octet < 0 or octet > 255:
            raise InvalidParameterError(
                f"Invalid IPv4 octet '{octet}' in '{ip_str}': must be 0..255."
            )
        value = (value << 8) | octet
    return value & UINT32_MASK


def int_to_ip(ip_int: int) -> str:
    """Convert an unsigned 32-bit integer to dotted-decimal IPv4 string."""
    ip_int &= UINT32_MASK
    return ".".join(str((ip_int >> shift) & 0xFF) for shift in (24, 16, 8, 0))


def prefix_to_mask_int(prefix: int) -> int:
    """Compute 32-bit subnet mask integer from CIDR prefix length using bitwise shift."""
    if not isinstance(prefix, int) or prefix < 0 or prefix > 32:
        raise InvalidParameterError(f"Invalid CIDR prefix '/{prefix}': must be 0..32.")
    if prefix == 0:
        return 0
    return (UINT32_MASK << (32 - prefix)) & UINT32_MASK


def prefix_to_wildcard_int(prefix: int) -> int:
    """Compute 32-bit OSPF/ACL wildcard mask using bitwise NOT masked to uint32."""
    mask = prefix_to_mask_int(prefix)
    # Explicit & UINT32_MASK prevents Python signed negative integer sign-extension bug
    return (~mask) & UINT32_MASK


def parse_cidr(cidr: str) -> Tuple[int, int, int, int]:
    """Parse 'A.B.C.D/P' into (network_int, prefix, mask_int, broadcast_int)."""
    if "/" not in cidr:
        raise InvalidParameterError(f"Invalid CIDR '{cidr}': missing '/prefix'.")
    ip_part, prefix_part = cidr.strip().split("/", 1)
    if not prefix_part.isdigit():
        raise InvalidParameterError(f"Invalid CIDR prefix '{prefix_part}' in '{cidr}'.")
    prefix = int(prefix_part)
    ip_val = ip_to_int(ip_part)
    mask = prefix_to_mask_int(prefix)
    network = ip_val & mask
    wildcard = (~mask) & UINT32_MASK
    broadcast = network | wildcard
    return network, prefix, mask, broadcast


def required_prefix_for_hosts(hosts_required: int) -> int:
    """Calculate the tightest IPv4 prefix length accommodating hosts + network + broadcast."""
    if hosts_required <= 0:
        raise InvalidParameterError(
            f"hosts_required must be >= 1 (received {hosts_required})."
        )
    # Total addresses needed = hosts + 2 (network ID + broadcast ID)
    host_bits = math.ceil(math.log2(hosts_required + 2))
    prefix = 32 - host_bits
    if prefix < 8:
        raise InvalidParameterError(
            f"Requested {hosts_required} hosts requires /{prefix}, which exceeds practical IPv4 subnetting."
        )
    return prefix


def verify_no_overlaps(allocations: List[SubnetAllocation]) -> bool:
    """Verify mathematically that no two allocated subnets share any IPv4 address."""
    sorted_ranges = sorted(allocations, key=lambda a: a.network_int)
    for i in range(len(sorted_ranges) - 1):
        curr = sorted_ranges[i]
        nxt = sorted_ranges[i + 1]
        if curr.broadcast_int >= nxt.network_int:
            return False
    return True


def compute_summary_route(allocations: List[SubnetAllocation]) -> str:
    """Compute the tightest contiguous CIDR supernet covering all allocated subnets via XOR."""
    if not allocations:
        return "0.0.0.0/0"
    min_ip = min(a.network_int for a in allocations)
    max_ip = max(a.broadcast_int for a in allocations)
    diff = min_ip ^ max_ip
    if diff == 0:
        return f"{int_to_ip(min_ip)}/32"
    differing_bits = diff.bit_length()
    summary_prefix = 32 - differing_bits
    summary_mask = prefix_to_mask_int(summary_prefix)
    summary_net = min_ip & summary_mask
    return f"{int_to_ip(summary_net)}/{summary_prefix}"


def allocate_vlsm(root_cidr: str, requests: List[SubnetRequest]) -> VLSMPlan:
    """Allocate non-overlapping IPv4 subnets via descending-order bitwise VLSM.

    Raises:
        InvalidParameterError: On malformed CIDR, duplicate VLAN IDs, or invalid host counts.
        AddressSpaceExhaustionError: When requested subnets exceed the root prefix capacity.
    """
    if not requests:
        raise InvalidParameterError("At least one subnet request is required for VLSM allocation.")

    seen_vlans = set()
    for req in requests:
        if req.vlan_id < 1 or req.vlan_id > 4094:
            raise InvalidParameterError(
                f"Subnet '{req.name}' has invalid IEEE 802.1Q VLAN ID {req.vlan_id} (must be 1..4094)."
            )
        if req.vlan_id in seen_vlans:
            raise InvalidParameterError(f"Duplicate VLAN ID {req.vlan_id} in subnet requests.")
        seen_vlans.add(req.vlan_id)
        if req.hosts_required <= 0:
            raise InvalidParameterError(
                f"Subnet '{req.name}' must request >= 1 host (received {req.hosts_required})."
            )

    root_net, root_prefix, _, root_broadcast = parse_cidr(root_cidr)
    root_total_addresses = (root_broadcast - root_net) + 1
    normalized_root_cidr = f"{int_to_ip(root_net)}/{root_prefix}"

    # Sort descending by required hosts (largest-first guarantees natural block alignment)
    ordered_requests = sorted(requests, key=lambda r: (-r.hosts_required, r.vlan_id))

    # Pre-check total block size required for clear diagnostic reporting
    total_required_blocks = sum(
        1 << (32 - required_prefix_for_hosts(r.hosts_required)) for r in ordered_requests
    )

    allocations: List[SubnetAllocation] = []
    cursor = root_net

    for req in ordered_requests:
        prefix = required_prefix_for_hosts(req.hosts_required)
        block_size = 1 << (32 - prefix)

        # Enforce bitwise CIDR block alignment: network_int % block_size == 0
        if cursor % block_size != 0:
            cursor = ((cursor // block_size) + 1) * block_size

        subnet_net = cursor
        subnet_mask_int = prefix_to_mask_int(prefix)
        wildcard_int = prefix_to_wildcard_int(prefix)
        subnet_broadcast = subnet_net | wildcard_int

        if subnet_broadcast > root_broadcast:
            raise AddressSpaceExhaustionError(
                f"AddressSpaceExhaustionError: Cannot allocate subnet '{req.name}' "
                f"(needs {req.hosts_required} hosts -> /{prefix}, block size {block_size}) "
                f"within root prefix {normalized_root_cidr} ({root_total_addresses} total IPs; "
                f"required sum of aligned blocks: {total_required_blocks}).",
                root_cidr=normalized_root_cidr,
                total_available_addresses=root_total_addresses,
                total_required_addresses=total_required_blocks,
            )

        usable_hosts = block_size - 2
        wasted_hosts = usable_hosts - req.hosts_required
        utilization_pct = round((req.hosts_required / usable_hosts) * 100.0, 2)

        first_usable = subnet_net + 1
        last_usable = subnet_broadcast - 1

        justification = (
            f"Allocated {int_to_ip(subnet_net)}/{prefix} (mask {int_to_ip(subnet_mask_int)}, "
            f"wildcard {int_to_ip(wildcard_int)}) for VLAN {req.vlan_id} ({req.name}): "
            f"2^{32 - prefix} - 2 = {usable_hosts} usable hosts satisfies {req.hosts_required} "
            f"requested endpoints at {utilization_pct:.1f}% efficiency ({wasted_hosts} spare IPs) "
            f"per RFC 4632/1878 VLSM."
        )

        allocations.append(
            SubnetAllocation(
                name=req.name,
                vlan_id=req.vlan_id,
                department=req.department,
                security_zone=req.security_zone,
                area_id=req.area_id,
                hosts_required=req.hosts_required,
                network_address=int_to_ip(subnet_net),
                prefix_length=prefix,
                cidr=f"{int_to_ip(subnet_net)}/{prefix}",
                subnet_mask=int_to_ip(subnet_mask_int),
                wildcard_mask=int_to_ip(wildcard_int),
                default_gateway=int_to_ip(first_usable),
                first_usable_host=int_to_ip(first_usable),
                last_usable_host=int_to_ip(last_usable),
                broadcast_address=int_to_ip(subnet_broadcast),
                block_size=block_size,
                usable_hosts=usable_hosts,
                wasted_hosts=wasted_hosts,
                utilization_pct=utilization_pct,
                network_int=subnet_net,
                broadcast_int=subnet_broadcast,
                justification=justification,
            )
        )
        cursor = subnet_broadcast + 1

    overlap_ok = verify_no_overlaps(allocations)
    allocated_addresses = sum(a.block_size for a in allocations)
    remaining_addresses = root_total_addresses - allocated_addresses
    total_hosts_requested = sum(a.hosts_required for a in allocations)
    total_usable_hosts = sum(a.usable_hosts for a in allocations)
    overall_utilization_pct = round((total_hosts_requested / total_usable_hosts) * 100.0, 2)
    summary_route = compute_summary_route(allocations)

    rationale = (
        f"Sorted {len(allocations)} subnet requests descending by host count and allocated "
        f"contiguous, block-aligned CIDR prefixes inside {normalized_root_cidr}. "
        f"Allocated {allocated_addresses:,} of {root_total_addresses:,} addresses "
        f"({remaining_addresses:,} reserved for future growth); host-to-usable efficiency is "
        f"{overall_utilization_pct:.2f}% ({total_hosts_requested:,}/{total_usable_hosts:,} usable IPs) "
        f"with mathematically verified zero overlap. Recommended summary supernet: {summary_route}."
    )

    return VLSMPlan(
        root_cidr=normalized_root_cidr,
        root_total_addresses=root_total_addresses,
        allocated_addresses=allocated_addresses,
        remaining_addresses=remaining_addresses,
        total_hosts_requested=total_hosts_requested,
        total_usable_hosts=total_usable_hosts,
        overall_utilization_pct=overall_utilization_pct,
        overlap_verified=overlap_ok,
        summary_cidr_recommendation=summary_route,
        allocations=allocations,
        rationale=rationale,
    )
