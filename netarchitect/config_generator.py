"""Copy-paste-ready Cisco IOS Configuration Generator for Switches, Routers, SVIs, and ACLs.

Compatible with Cisco Packet Tracer and GNS3 IOSv/IOS images.
"""

from __future__ import annotations

from typing import List

from .models import MediaDecision, NetworkSpec, RoutingDecision, SubnetAllocation, VLSMPlan
from .vlsm_engine import int_to_ip, parse_cidr, prefix_to_mask_int


def _sanitize_hostname(name: str) -> str:
    cleaned = "".join(ch if ch.isalnum() or ch == "-" else "-" for ch in name.upper())
    while "--" in cleaned:
        cleaned = cleaned.replace("--", "-")
    return cleaned.strip("-")[:24] or "NETARCH"


def _format_vlan_list(allocations: List[SubnetAllocation]) -> str:
    return ",".join(str(a.vlan_id) for a in sorted(allocations, key=lambda x: x.vlan_id))


def generate_cisco_ios_config(
    spec: NetworkSpec,
    media_decisions: List[MediaDecision],
    vlsm_plan: VLSMPlan,
    routing: RoutingDecision,
) -> str:
    """Generate deployment-ready Cisco IOS configurations for Core Switch and Edge Router."""
    host_prefix = _sanitize_hostname(spec.profile_id)
    core_sw = f"CORE-SW-{host_prefix}"
    edge_rtr = f"EDGE-RTR-{host_prefix}"
    vlan_csv = _format_vlan_list(vlsm_plan.allocations)
    sorted_allocs = sorted(vlsm_plan.allocations, key=lambda a: a.vlan_id)

    mgmt_alloc = next(
        (a for a in sorted_allocs if a.security_zone == "management"),
        sorted_allocs[-1],
    )
    iot_allocs = [a for a in sorted_allocs if a.security_zone in ("iot", "guest")]

    lines: List[str] = [
        "!" + "=" * 77,
        f"! NetArchitect Generated Cisco IOS Configuration — {spec.project_name}",
        f"! Profile: {spec.profile_id} | Topology: {routing.topology_tier}",
        f"! Root Prefix: {vlsm_plan.root_cidr} | Summary Route: {vlsm_plan.summary_cidr_recommendation}",
        f"! Routing: {routing.l3_routing_protocol}",
        "! Target: Cisco Packet Tracer / GNS3 (IOS 15.x)",
        "!" + "=" * 77,
        "!",
        "! --- ARCHITECTURAL MEDIA SUMMARY ---",
    ]
    for md in media_decisions:
        lines.append(f"! Link [{md.link_name}] ({md.distance_m:g}m): {md.media_type} | {md.transceiver}")

    # =========================================================================
    # SECTION 1: CORE / DISTRIBUTION MULTILAYER SWITCH
    # =========================================================================
    lines.extend([
        "!",
        "!" + "-" * 77,
        f"! DEVICE 1: CORE MULTILAYER SWITCH ({core_sw})",
        "!" + "-" * 77,
        "enable",
        "configure terminal",
        f"hostname {core_sw}",
        "no ip domain-lookup",
        "ip routing",
        "spanning-tree mode rapid-pvst",
        f"spanning-tree vlan {vlan_csv} priority 4096",
        "spanning-tree portfast bpduguard default",
        "!",
        "! --- IEEE 802.1Q VLAN DEFINITIONS ---",
    ])

    for alloc in sorted_allocs:
        vlan_name = alloc.name.replace(" ", "_")[:32]
        lines.extend([
            f"vlan {alloc.vlan_id}",
            f" name {vlan_name}",
            " exit",
        ])

    # Trunk Port-Channel with explicit pruned VLAN list (NEVER 'allowed vlan all')
    lines.extend([
        "!",
        "! --- LACP UPLINK TRUNK (PRUNED ALLOWED VLANS — ANTI VLAN-HOPPING) ---",
        "interface Port-channel1",
        " description Trunk_To_Access_Distribution_Switches",
        " switchport trunk encapsulation dot1q",
        " switchport mode trunk",
        f" switchport trunk allowed vlan {vlan_csv}",
        " switchport nonegotiate",
        " no shutdown",
        " exit",
        "!",
        "interface range GigabitEthernet0/1 - 2",
        " description LACP_Member_Links",
        " switchport trunk encapsulation dot1q",
        " switchport mode trunk",
        f" switchport trunk allowed vlan {vlan_csv}",
        " channel-group 1 mode active",
        " no shutdown",
        " exit",
        "!",
        "! --- SAMPLE ACCESS & POE+ PORT CONFIGURATION ---",
    ])

    primary_user_vlan = sorted_allocs[0].vlan_id
    lines.extend([
        "interface range FastEthernet0/1 - 20",
        f" description Access_Endpoints_VLAN_{primary_user_vlan}",
        " switchport mode access",
        f" switchport access vlan {primary_user_vlan}",
        " spanning-tree portfast",
        " spanning-tree bpduguard enable",
    ])
    if spec.poe_ap_count > 0:
        lines.append(" power inline auto")
    lines.extend([
        " no shutdown",
        " exit",
        "!",
        "! --- SWITCH VIRTUAL INTERFACES (SVIs) & HSRP FAILOVER ---",
    ])

    for idx, alloc in enumerate(sorted_allocs):
        # Assign .1 as HSRP VIP if dual-homed (and .2 as switch physical IP), else .1 directly
        gw_int = alloc.network_int + 1
        if routing.failover_mechanism.startswith("HSRP") and alloc.usable_hosts >= 3:
            svi_ip = int_to_ip(gw_int + 1)
            hsrp_vip = int_to_ip(gw_int)
        else:
            svi_ip = int_to_ip(gw_int)
            hsrp_vip = None

        lines.extend([
            f"interface Vlan{alloc.vlan_id}",
            f" description {alloc.name} ({alloc.department}) - {alloc.cidr}",
            f" ip address {svi_ip} {alloc.subnet_mask}",
        ])
        if hsrp_vip:
            lines.extend([
                f" standby version 2",
                f" standby {alloc.vlan_id} ip {hsrp_vip}",
                f" standby {alloc.vlan_id} priority 110",
                f" standby {alloc.vlan_id} preempt",
            ])
        if alloc.security_zone in ("iot", "guest"):
            lines.append(f" ip access-group ACL_ISOLATE_{alloc.security_zone.upper()} in")
        elif alloc.security_zone == "management":
            lines.append(" ip access-group ACL_PROTECT_MGMT in")
        lines.extend([
            " no shutdown",
            " exit",
        ])

    # Routed transit link between Core Switch and Edge Router (172.31.255.0/30)
    lines.extend([
        "!",
        "! --- L3 ROUTED UPLINK TO EDGE ROUTER ---",
        "interface GigabitEthernet0/24",
        f" description L3_Transit_To_{edge_rtr}",
        " no switchport",
        " ip address 172.31.255.2 255.255.255.252",
        " no shutdown",
        " exit",
        "!",
        "! --- EXTENDED ACCESS CONTROL LISTS (BITWISE WILDCARDS) ---",
        "ip access-list extended ACL_PROTECT_MGMT",
        f" permit ip {mgmt_alloc.network_address} {mgmt_alloc.wildcard_mask} {mgmt_alloc.network_address} {mgmt_alloc.wildcard_mask}",
        " deny ip any any log",
        " exit",
    ])

    for zone in sorted({a.security_zone for a in iot_allocs}):
        lines.append(f"ip access-list extended ACL_ISOLATE_{zone.upper()}")
        for alloc in iot_allocs:
            if alloc.security_zone == zone:
                lines.append(
                    f" deny ip {alloc.network_address} {alloc.wildcard_mask} "
                    f"{mgmt_alloc.network_address} {mgmt_alloc.wildcard_mask} log"
                )
        lines.extend([
            " permit ip any any",
            " exit",
        ])

    # Core Switch OSPF
    lines.extend([
        "!",
        "! --- CORE SWITCH OSPF PROCESS ---",
        "router ospf 1",
        " router-id 1.1.1.1",
        " passive-interface default",
        " no passive-interface GigabitEthernet0/24",
    ])
    for alloc in sorted_allocs:
        area = 0 if routing.ospf_mode == "single_area" else alloc.area_id
        lines.append(
            f" network {alloc.network_address} {alloc.wildcard_mask} area {area}"
        )
    lines.extend([
        " network 172.31.255.0 0.0.0.3 area 0",
        " exit",
        "end",
        "write memory",
    ])

    # =========================================================================
    # SECTION 2: EDGE / WAN ROUTER
    # =========================================================================
    summary_net, summary_prefix, summary_mask_int, _ = parse_cidr(
        vlsm_plan.summary_cidr_recommendation
    )
    summary_ip = int_to_ip(summary_net)
    summary_mask = int_to_ip(summary_mask_int)

    lines.extend([
        "!",
        "!" + "-" * 77,
        f"! DEVICE 2: EDGE / WAN ROUTER ({edge_rtr})",
        "!" + "-" * 77,
        "enable",
        "configure terminal",
        f"hostname {edge_rtr}",
        "no ip domain-lookup",
        "!",
    ])

    # Optional QoS LLQ policy (Metro MAN / Sub-5ms SLA)
    if routing.qos_profile:
        lines.extend([
            "! --- DIFFSERV LLQ QOS POLICY (SUB-5MS SLA) ---",
            "class-map match-any CM_REALTIME_EF",
            " match ip dscp ef",
            " exit",
            "class-map match-any CM_FINTECH_AF41",
            " match ip dscp af41",
            " exit",
            "policy-map PM_METRO_SLA_OUT",
            " class CM_REALTIME_EF",
            "  priority percent 30",
            " class CM_FINTECH_AF41",
            "  bandwidth percent 40",
            "  random-detect dscp-based",
            " class class-default",
            "  fair-queue",
            " exit",
            "!",
        ])

    # Optional IPsec IKEv2 VPN (Global WAN / Cloud VPC)
    if routing.ipsec_vpn_enabled:
        lines.extend([
            "! --- IPSEC IKEV2 SITE-TO-SITE / CLOUD VPC TUNNEL (RFC 7296) ---",
            "crypto ikev2 proposal IKEV2_PROP_GCM",
            " encryption aes-gcm-256",
            " prf sha384",
            " group 19",
            " exit",
            "crypto ikev2 policy IKEV2_POLICY",
            " proposal IKEV2_PROP_GCM",
            " exit",
            "crypto ikev2 keyring CLOUD_KEYRING",
            " peer CLOUD_VPC_GW",
            "  address 203.0.113.2",
            "  pre-shared-key local <REPLACE_WITH_VAULT_PSK>",
            "  pre-shared-key remote <REPLACE_WITH_VAULT_PSK>",
            " exit",
            "crypto ikev2 profile IKEV2_CLOUD_PROFILE",
            " match identity remote address 203.0.113.2 255.255.255.255",
            " authentication remote pre-share",
            " authentication local pre-share",
            " keyring local CLOUD_KEYRING",
            " exit",
            "crypto ipsec transform-set TS_AES256_GCM esp-gcm 256",
            " mode tunnel",
            " exit",
            "crypto ipsec profile IPSEC_VTI_PROFILE",
            " set transform-set TS_AES256_GCM",
            " set ikev2-profile IKEV2_CLOUD_PROFILE",
            " exit",
            "interface Tunnel0",
            " description Encrypted_VTI_To_Cloud_VPC",
            " ip address 169.254.100.1 255.255.255.252",
            " tunnel source GigabitEthernet0/1",
            " tunnel mode ipsec ipv4",
            " tunnel destination 203.0.113.2",
            " tunnel protection ipsec profile IPSEC_VTI_PROFILE",
            " no shutdown",
            " exit",
            "!",
        ])

    # Router Interfaces
    lines.extend([
        "! --- ROUTER INTERFACES ---",
        "interface GigabitEthernet0/0",
        f" description L3_Transit_To_{core_sw}",
        " ip address 172.31.255.1 255.255.255.252",
        " no shutdown",
        " exit",
        "interface GigabitEthernet0/1",
        " description Primary_WAN_Carrier_Uplink",
        " ip address 198.51.100.1 255.255.255.252",
    ])
    if routing.qos_profile:
        lines.append(" service-policy output PM_METRO_SLA_OUT")
    lines.extend([
        " no shutdown",
        " exit",
    ])

    if spec.dual_homed_failover:
        lines.extend([
            "interface GigabitEthernet0/2",
            " description Secondary_Failover_Uplink",
            " ip address 198.51.100.5 255.255.255.252",
        ])
        if routing.qos_profile:
            lines.append(" service-policy output PM_METRO_SLA_OUT")
        lines.extend([
            " no shutdown",
            " exit",
        ])

    # Router OSPF
    lines.extend([
        "!",
        "! --- EDGE ROUTER OSPF CONFIGURATION ---",
        "router ospf 1",
        " router-id 2.2.2.2",
        " network 172.31.255.0 0.0.0.3 area 0",
    ])
    if routing.route_summarization:
        non_zero_areas = sorted({a.area_id for a in sorted_allocs if a.area_id != 0})
        for area in non_zero_areas:
            lines.append(f" area {area} range {summary_ip} {summary_mask}")
    lines.append(" exit")

    # Router eBGP (if Multi-Site / Cloud VPC)
    if routing.bgp_enabled:
        peer_ip = "169.254.100.2" if routing.ipsec_vpn_enabled else "198.51.100.2"
        lines.extend([
            "!",
            "! --- eBGP PEERING & CIDR ROUTE SUMMARIZATION (RFC 4271) ---",
            f"router bgp {spec.local_asn}",
            " bgp router-id 2.2.2.2",
            " bgp log-neighbor-changes",
            f" neighbor {peer_ip} remote-as {spec.peer_asn}",
            f" neighbor {peer_ip} description Remote_WAN_Cloud_Peer",
            " address-family ipv4 unicast",
            f"  network {summary_ip} mask {summary_mask}",
            f"  aggregate-address {summary_ip} {summary_mask} summary-only",
            f"  neighbor {peer_ip} activate",
            " exit-address-family",
            " exit",
            f"ip route {summary_ip} {summary_mask} Null0",
        ])

    lines.extend([
        "!",
        "end",
        "write memory",
        "",
    ])

    return "\n".join(lines)
