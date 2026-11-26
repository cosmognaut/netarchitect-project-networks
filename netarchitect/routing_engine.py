"""L2/L3 Topology, Routing Protocol, QoS, Security, and Resiliency Decision Engine."""

from __future__ import annotations

from typing import Dict, List, Optional

from .models import NetworkSpec, RoutingDecision, VLSMPlan


def decide_routing_and_topology(spec: NetworkSpec, vlsm_plan: VLSMPlan) -> RoutingDecision:
    """Select L2/L3 architecture and generate RFC-backed justifications."""
    subnet_count = len(vlsm_plan.allocations)
    multi_boundary = (
        spec.autonomous_system_count > 1
        or spec.cloud_vpc_connected
        or spec.topology_scale == "global_wan"
    )
    large_or_multi_site = spec.site_count > 3 or subnet_count >= 50

    justifications: Dict[str, str] = {}

    # 1. Topology Tier
    if spec.topology_scale == "campus_lan":
        topology_tier = "Three-Tier / Collapsed-Core Campus LAN (Core-Distribution + Access)"
        justifications["topology_tier"] = (
            f"Selected {topology_tier} for {spec.site_count} buildings and "
            f"{spec.total_endpoints:,} endpoints to isolate broadcast domains per building "
            "while maintaining deterministic L2/L3 fault boundaries."
        )
    elif spec.topology_scale == "metro_man":
        topology_tier = "Dual-Homed Metro Ethernet MAN (HQ Core + EVPL Fiber Ring to Remote Sites)"
        justifications["topology_tier"] = (
            f"Selected {topology_tier} across {spec.site_count} metro sites ({spec.total_endpoints:,} "
            f"users) with dual-homed carrier diversity to guarantee sub-{spec.max_latency_ms:g}ms "
            "latency and automatic failover."
        )
    else:
        topology_tier = "Hub-and-Spoke / Partial-Mesh Global WAN with Cloud VPC Transit Gateway"
        justifications["topology_tier"] = (
            f"Selected {topology_tier} spanning {spec.site_count} geographically distributed sites "
            f"plus Cloud VPC connectivity for {spec.total_endpoints:,} IoT/scanner endpoints, "
            "minimizing WAN routing table bloat through hierarchical aggregation."
        )

    # 2. L2 Protocols
    l2_protocols: List[str] = ["IEEE 802.1Q VLAN Trunking (Explicit Pruned Allowed-VLANs)"]
    if spec.topology_scale == "campus_lan":
        l2_protocols.append("Rapid PVST+ / RSTP (IEEE 802.1w) with Root Guard & BPDU Guard")
        justifications["l2_switching"] = (
            "Enabled IEEE 802.1Q VLAN segmentation with explicit trunk pruning (never 'allowed vlan all') "
            "to prevent VLAN hopping and unnecessary broadcast flooding, paired with IEEE 802.1w RSTP "
            "for <1s L2 loop-free convergence and BPDU Guard on access ports."
        )
    elif spec.topology_scale == "metro_man":
        l2_protocols.append("MEF EVPL (Ethernet Virtual Private Line) + IEEE 802.1Q Q-in-Q")
        l2_protocols.append("LACP (IEEE 802.3ad) + RSTP (IEEE 802.1w)")
        justifications["l2_switching"] = (
            "Selected MEF EVPL over OS2 SMF with IEEE 802.1Q VLAN preservation and LACP link "
            "aggregation to provide dedicated point-to-point metro Ethernet bandwidth with "
            "deterministic SLA enforcement."
        )
    else:
        l2_protocols.append("IEEE 802.1Q Local Branch VLANs + IoT Port-Security & BPDU Guard")
        justifications["l2_switching"] = (
            "Enforced IEEE 802.1Q VLAN isolation separating IoT/scanner subnets from corporate "
            "management planes, with switchport port-security and BPDU Guard at branch access edges."
        )

    # 3. L3 Routing Protocol (Specification Rules)
    if not multi_boundary and not large_or_multi_site:
        l3_routing_protocol = "Single-Area OSPF (Area 0)"
        ospf_mode = "single_area"
        bgp_enabled = False
        route_summarization = False
        justifications["l3_routing"] = (
            f"Selected Single-Area OSPF (Area 0, RFC 2328) because the network operates within a "
            f"single autonomous system with {subnet_count} subnets (<50 threshold) and "
            f"{spec.site_count} local sites. Link-state Dijkstra SPF delivers sub-second "
            "convergence with minimal LSDB memory overhead."
        )
    elif multi_boundary:
        l3_routing_protocol = "Multi-Area OSPF (IGP) + eBGP (RFC 4271 External/Cloud Peering)"
        ospf_mode = "multi_area"
        bgp_enabled = True
        route_summarization = True
        justifications["l3_routing"] = (
            f"Selected Multi-Area OSPF (Area 0 backbone + regional areas) paired with eBGP "
            f"(AS {spec.local_asn} <-> AS {spec.peer_asn}, RFC 4271) because the topology crosses "
            f"multi-site / multi-cloud boundaries ({spec.site_count} sites, Cloud VPC="
            f"{spec.cloud_vpc_connected}). eBGP enforces routing domain isolation and AS-path "
            f"policy control, while CIDR route summarization ({vlsm_plan.summary_cidr_recommendation}) "
            "shrinks global FIB/RIB tables and dampens link-flap LSA flooding."
        )
    else:
        l3_routing_protocol = "Multi-Area OSPF (Area 0 Backbone + ABR Summarization)"
        ospf_mode = "multi_area"
        bgp_enabled = False
        route_summarization = True
        justifications["l3_routing"] = (
            f"Selected Multi-Area OSPF (RFC 2328) because the topology has {subnet_count} subnets "
            f"across {spec.site_count} sites. Partitioning into Area 0 and non-backbone areas "
            "confines Type-1/Type-2 LSA SPF recalculations locally and enables ABR Type-3 route "
            f"summarization ({vlsm_plan.summary_cidr_recommendation})."
        )

    # 4. Failover & Resiliency
    if spec.dual_homed_failover:
        failover_mechanism = "HSRP (RFC 2281) Active/Standby Gateways + Dual-Homed Redundant Uplinks"
        justifications["failover"] = (
            "Configured HSRP v2 with preempt and uplink object tracking alongside dual-homed "
            "redundant uplinks so a single core switch or carrier fiber cut fails over in <1s "
            "without dropping active TCP sessions."
        )
    else:
        failover_mechanism = "Single-Homed Gateway (Standard RSTP Uplink)"
        justifications["failover"] = (
            "Single-homed gateway design selected per parameter configuration; consider enabling "
            "dual_homed_failover for mission-critical HA workloads."
        )

    # 5. QoS Policy
    qos_profile: Optional[str] = None
    if spec.qos_required or spec.max_latency_ms <= 5.0:
        qos_profile = "DiffServ LLQ (RFC 4594): DSCP EF Strict Priority (<5ms), AF41/AF31 Assured"
        justifications["qos"] = (
            f"Enabled Low-Latency Queueing (LLQ, RFC 4594) with DSCP EF (46) strict priority "
            f"(30% bandwidth cap) and DSCP AF41/AF31 assured forwarding to guarantee the "
            f"<{spec.max_latency_ms:g}ms latency SLA for real-time/FinTech traffic under congestion."
        )

    # 6. WAN IPsec Security
    ipsec_vpn_enabled = spec.ipsec_vpn_required or spec.cloud_vpc_connected
    if ipsec_vpn_enabled:
        justifications["security_vpn"] = (
            "Enabled Route-Based IPsec VPN (IKEv2, RFC 7296) using AES-256-GCM encryption, "
            "SHA-384 integrity, and DH Group 19 (ECP-256) with VTI tunnels to provide "
            "confidentiality, authentication, and replay protection across public WAN/Cloud links."
        )
    else:
        justifications["security_acl"] = (
            "Applied Extended Cisco IOS ACLs with bitwise-derived wildcard masks to enforce "
            "least-privilege inter-VLAN access and isolate management SVIs."
        )

    return RoutingDecision(
        topology_tier=topology_tier,
        l2_protocols=l2_protocols,
        l3_routing_protocol=l3_routing_protocol,
        ospf_mode=ospf_mode,
        bgp_enabled=bgp_enabled,
        route_summarization=route_summarization,
        ipsec_vpn_enabled=ipsec_vpn_enabled,
        qos_profile=qos_profile,
        failover_mechanism=failover_mechanism,
        justifications=justifications,
    )
