"""Data models for NetArchitect inputs, algorithmic decisions, and outputs."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class LinkSpec:
    """Specification for a physical network link."""

    name: str
    role: str  # "access", "backbone", "man_uplink", "wan_uplink"
    distance_m: float
    bandwidth_gbps: float = 10.0
    requested_media: Optional[str] = None  # None (auto), "copper", "mmf", "smf"
    redundant: bool = True
    poe_required: bool = False


@dataclass
class SubnetRequest:
    """Host allocation request for a VLAN / subnet."""

    name: str
    vlan_id: int
    hosts_required: int
    department: str = "General"
    security_zone: str = "internal"  # "internal", "management", "iot", "dmz", "voice", "guest"
    area_id: int = 0
    poe_endpoints: int = 0


@dataclass
class NetworkSpec:
    """Complete input specification for an enterprise network architecture."""

    project_name: str
    profile_id: str  # "campus_lan", "metro_man", "global_wan", or "custom"
    topology_scale: str  # "campus_lan", "metro_man", "global_wan"
    site_count: int
    total_endpoints: int
    root_cidr: str
    autonomous_system_count: int = 1
    cloud_vpc_connected: bool = False
    dual_homed_failover: bool = True
    max_latency_ms: float = 20.0
    qos_required: bool = False
    ipsec_vpn_required: bool = False
    poe_ap_count: int = 0
    local_asn: int = 65001
    peer_asn: int = 65100
    links: List[LinkSpec] = field(default_factory=list)
    subnets: List[SubnetRequest] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "NetworkSpec":
        """Construct a NetworkSpec from a parsed JSON dictionary."""
        links = [LinkSpec(**item) for item in data.get("links", [])]
        subnets = [SubnetRequest(**item) for item in data.get("subnets", [])]
        return cls(
            project_name=data.get("project_name", "Custom Network"),
            profile_id=data.get("profile_id", "custom"),
            topology_scale=data.get("topology_scale", "campus_lan"),
            site_count=int(data.get("site_count", 1)),
            total_endpoints=int(data.get("total_endpoints", 100)),
            root_cidr=str(data.get("root_cidr", "10.0.0.0/16")),
            autonomous_system_count=int(data.get("autonomous_system_count", 1)),
            cloud_vpc_connected=bool(data.get("cloud_vpc_connected", False)),
            dual_homed_failover=bool(data.get("dual_homed_failover", True)),
            max_latency_ms=float(data.get("max_latency_ms", 20.0)),
            qos_required=bool(data.get("qos_required", False)),
            ipsec_vpn_required=bool(data.get("ipsec_vpn_required", False)),
            poe_ap_count=int(data.get("poe_ap_count", 0)),
            local_asn=int(data.get("local_asn", 65001)),
            peer_asn=int(data.get("peer_asn", 65100)),
            links=links,
            subnets=subnets,
        )


@dataclass
class OpticalBudget:
    """Optical link power budget calculation for fiber links."""

    wavelength_nm: int
    attenuation_db_per_km: float
    fiber_loss_db: float
    connector_and_splice_loss_db: float
    total_loss_db: float
    power_budget_db: float
    margin_db: float


@dataclass
class MediaDecision:
    """L1 physical media and transceiver recommendation with engineering rationale."""

    link_name: str
    role: str
    distance_m: float
    bandwidth_gbps: float
    media_type: str
    transceiver: str
    ieee_standard: str
    redundancy_protocol: str
    poe_standard: Optional[str]
    optical_budget: Optional[OpticalBudget]
    justification: str


@dataclass
class SubnetAllocation:
    """Bitwise-computed VLSM subnet allocation record."""

    name: str
    vlan_id: int
    department: str
    security_zone: str
    area_id: int
    hosts_required: int
    network_address: str
    prefix_length: int
    cidr: str
    subnet_mask: str
    wildcard_mask: str
    default_gateway: str
    first_usable_host: str
    last_usable_host: str
    broadcast_address: str
    block_size: int
    usable_hosts: int
    wasted_hosts: int
    utilization_pct: float
    network_int: int
    broadcast_int: int
    justification: str


@dataclass
class VLSMPlan:
    """Complete VLSM allocation plan with aggregate utilization statistics."""

    root_cidr: str
    root_total_addresses: int
    allocated_addresses: int
    remaining_addresses: int
    total_hosts_requested: int
    total_usable_hosts: int
    overall_utilization_pct: float
    overlap_verified: bool
    summary_cidr_recommendation: str
    allocations: List[SubnetAllocation]
    rationale: str


@dataclass
class RoutingDecision:
    """L2/L3 topology, resiliency, routing, QoS, and security recommendations."""

    topology_tier: str
    l2_protocols: List[str]
    l3_routing_protocol: str
    ospf_mode: str
    bgp_enabled: bool
    route_summarization: bool
    ipsec_vpn_enabled: bool
    qos_profile: Optional[str]
    failover_mechanism: str
    justifications: Dict[str, str]


@dataclass
class ArchitecturePlan:
    """Full output bundle returned by NetArchitectEngine."""

    spec: NetworkSpec
    media_decisions: List[MediaDecision]
    vlsm_plan: VLSMPlan
    routing_decision: RoutingDecision
    rationale_log: List[str]
    cisco_ios_config: str

    def to_dict(self) -> Dict[str, Any]:
        """Serialize the complete architecture plan to a JSON-compatible dictionary."""
        return asdict(self)
