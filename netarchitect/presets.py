"""Built-in enterprise network presets matching CIC-307 NetArchitect Specification."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List

from .exceptions import InvalidParameterError
from .models import LinkSpec, NetworkSpec, SubnetRequest

PRESET_REGISTRY: Dict[str, NetworkSpec] = {
    "campus_lan": NetworkSpec(
        project_name="Profile 1: Campus LAN (3 Buildings, 1,600 Endpoints)",
        profile_id="campus_lan",
        topology_scale="campus_lan",
        site_count=3,
        total_endpoints=1600,
        root_cidr="10.10.0.0/20",
        autonomous_system_count=1,
        cloud_vpc_connected=False,
        dual_homed_failover=True,
        max_latency_ms=10.0,
        qos_required=False,
        ipsec_vpn_required=False,
        poe_ap_count=120,
        links=[
            LinkSpec(
                name="Access_Desk_Drops_BldgA",
                role="access",
                distance_m=75.0,
                bandwidth_gbps=10.0,
                requested_media="auto",
                redundant=False,
                poe_required=True,
            ),
            LinkSpec(
                name="Backbone_Core_To_BldgB",
                role="backbone",
                distance_m=240.0,
                bandwidth_gbps=10.0,
                requested_media="auto",
                redundant=True,
                poe_required=False,
            ),
            LinkSpec(
                name="Backbone_Core_To_BldgC",
                role="backbone",
                distance_m=360.0,
                bandwidth_gbps=10.0,
                requested_media="auto",
                redundant=True,
                poe_required=False,
            ),
        ],
        subnets=[
            SubnetRequest(
                name="Student_Labs_Workstations",
                vlan_id=10,
                hosts_required=900,
                department="Academic Labs",
                security_zone="internal",
                area_id=0,
            ),
            SubnetRequest(
                name="Faculty_Staff_LAN",
                vlan_id=20,
                hosts_required=350,
                department="Faculty & Admin",
                security_zone="internal",
                area_id=0,
            ),
            SubnetRequest(
                name="Campus_WiFi_PoE_APs",
                vlan_id=30,
                hosts_required=200,
                department="Wireless Infrastructure",
                security_zone="internal",
                area_id=0,
                poe_endpoints=120,
            ),
            SubnetRequest(
                name="Campus_Guest_WiFi",
                vlan_id=40,
                hosts_required=120,
                department="Visitors",
                security_zone="guest",
                area_id=0,
            ),
            SubnetRequest(
                name="Network_Management_OOB",
                vlan_id=99,
                hosts_required=30,
                department="NetOps",
                security_zone="management",
                area_id=0,
            ),
        ],
    ),
    "metro_man": NetworkSpec(
        project_name="Profile 2: Metro MAN (HQ + 2 Remote FinTech Sites, 15-35km)",
        profile_id="metro_man",
        topology_scale="metro_man",
        site_count=3,
        total_endpoints=450,
        root_cidr="10.20.0.0/22",
        autonomous_system_count=1,
        cloud_vpc_connected=False,
        dual_homed_failover=True,
        max_latency_ms=4.5,
        qos_required=True,
        ipsec_vpn_required=False,
        poe_ap_count=30,
        links=[
            LinkSpec(
                name="HQ_Access_Trading_Floor",
                role="access",
                distance_m=60.0,
                bandwidth_gbps=10.0,
                requested_media="auto",
                redundant=True,
                poe_required=True,
            ),
            LinkSpec(
                name="EVPL_HQ_To_RemoteSite1_Colo",
                role="man_uplink",
                distance_m=22_000.0,
                bandwidth_gbps=10.0,
                requested_media="auto",
                redundant=True,
                poe_required=False,
            ),
            LinkSpec(
                name="EVPL_HQ_To_RemoteSite2_DR",
                role="man_uplink",
                distance_m=34_000.0,
                bandwidth_gbps=10.0,
                requested_media="auto",
                redundant=True,
                poe_required=False,
            ),
        ],
        subnets=[
            SubnetRequest(
                name="HQ_Trading_And_Users",
                vlan_id=110,
                hosts_required=240,
                department="HQ Operations",
                security_zone="internal",
                area_id=0,
            ),
            SubnetRequest(
                name="FinTech_Colo_Matching_Engine",
                vlan_id=120,
                hosts_required=110,
                department="FinTech Colo",
                security_zone="dmz",
                area_id=0,
            ),
            SubnetRequest(
                name="DR_Site_Replication",
                vlan_id=130,
                hosts_required=60,
                department="Disaster Recovery",
                security_zone="internal",
                area_id=0,
            ),
            SubnetRequest(
                name="Voice_Comms_LowLatency",
                vlan_id=140,
                hosts_required=30,
                department="Dealing Desk Voice",
                security_zone="voice",
                area_id=0,
            ),
            SubnetRequest(
                name="Metro_Core_Management",
                vlan_id=199,
                hosts_required=14,
                department="NetOps",
                security_zone="management",
                area_id=0,
            ),
        ],
    ),
    "global_wan": NetworkSpec(
        project_name="Profile 3: Global WAN (4 Cities + Cloud VPC, 2,000 IoT/Scanners)",
        profile_id="global_wan",
        topology_scale="global_wan",
        site_count=5,
        total_endpoints=2000,
        root_cidr="10.30.0.0/19",
        autonomous_system_count=2,
        cloud_vpc_connected=True,
        dual_homed_failover=True,
        max_latency_ms=45.0,
        qos_required=True,
        ipsec_vpn_required=True,
        poe_ap_count=80,
        local_asn=65010,
        peer_asn=64512,
        links=[
            LinkSpec(
                name="Warehouse_Scanner_Access",
                role="access",
                distance_m=85.0,
                bandwidth_gbps=1.0,
                requested_media="auto",
                redundant=False,
                poe_required=True,
            ),
            LinkSpec(
                name="Hub_Campus_InterFloor_Backbone",
                role="backbone",
                distance_m=300.0,
                bandwidth_gbps=10.0,
                requested_media="auto",
                redundant=True,
                poe_required=False,
            ),
            LinkSpec(
                name="WAN_Delhi_To_Mumbai_IPsec",
                role="wan_uplink",
                distance_m=1_400_000.0,
                bandwidth_gbps=10.0,
                requested_media="auto",
                redundant=True,
                poe_required=False,
            ),
            LinkSpec(
                name="WAN_Global_To_Cloud_VPC",
                role="wan_uplink",
                distance_m=4_100_000.0,
                bandwidth_gbps=10.0,
                requested_media="auto",
                redundant=True,
                poe_required=False,
            ),
        ],
        subnets=[
            SubnetRequest(
                name="Delhi_Hub_IoT_Scanners",
                vlan_id=210,
                hosts_required=700,
                department="Delhi Logistics Hub",
                security_zone="iot",
                area_id=10,
            ),
            SubnetRequest(
                name="Mumbai_Port_IoT_Scanners",
                vlan_id=220,
                hosts_required=500,
                department="Mumbai Hub",
                security_zone="iot",
                area_id=20,
            ),
            SubnetRequest(
                name="Singapore_APAC_Scanners",
                vlan_id=230,
                hosts_required=450,
                department="Singapore Hub",
                security_zone="iot",
                area_id=30,
            ),
            SubnetRequest(
                name="Frankfurt_EU_Scanners",
                vlan_id=240,
                hosts_required=300,
                department="Frankfurt Hub",
                security_zone="iot",
                area_id=40,
            ),
            SubnetRequest(
                name="Cloud_VPC_Telemetry_Ingest",
                vlan_id=250,
                hosts_required=50,
                department="Cloud VPC",
                security_zone="dmz",
                area_id=0,
            ),
            SubnetRequest(
                name="Global_WAN_Management",
                vlan_id=299,
                hosts_required=28,
                department="Global NOC",
                security_zone="management",
                area_id=0,
            ),
        ],
    ),
}


def list_presets() -> List[str]:
    """Return all available built-in preset identifiers."""
    return list(PRESET_REGISTRY.keys())


def get_preset(profile_id: str) -> NetworkSpec:
    """Retrieve a built-in NetworkSpec preset by ID."""
    key = profile_id.strip().lower()
    if key not in PRESET_REGISTRY:
        raise InvalidParameterError(
            f"Unknown preset '{profile_id}'. Available presets: {', '.join(list_presets())}."
        )
    return PRESET_REGISTRY[key]


def load_spec_from_json(path: str | Path) -> NetworkSpec:
    """Load and parse a NetworkSpec from a JSON file."""
    file_path = Path(path)
    if not file_path.exists():
        raise InvalidParameterError(f"JSON specification file not found: {file_path}")
    with file_path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    return NetworkSpec.from_dict(data)
