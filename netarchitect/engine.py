"""Core NetArchitect Engine orchestrating L1/L2 media, bitwise VLSM, L3 routing, and Cisco IOS export."""

from __future__ import annotations

import json
from pathlib import Path
from typing import List

from .config_generator import generate_cisco_ios_config
from .exceptions import InvalidParameterError
from .media_engine import evaluate_all_links
from .models import ArchitecturePlan, NetworkSpec
from .routing_engine import decide_routing_and_topology
from .vlsm_engine import allocate_vlsm


class NetArchitectEngine:
    """End-to-end Algorithmic Network Planning & Self-Explaining Architecture Engine."""

    def validate_spec(self, spec: NetworkSpec) -> None:
        """Validate top-level structural parameters before executing rule engines."""
        if spec.site_count <= 0:
            raise InvalidParameterError(f"site_count must be >= 1 (received {spec.site_count}).")
        if spec.total_endpoints <= 0:
            raise InvalidParameterError(
                f"total_endpoints must be >= 1 (received {spec.total_endpoints})."
            )
        if spec.max_latency_ms <= 0:
            raise InvalidParameterError(
                f"max_latency_ms must be > 0 (received {spec.max_latency_ms})."
            )
        if spec.topology_scale not in ("campus_lan", "metro_man", "global_wan"):
            raise InvalidParameterError(
                f"Invalid topology_scale '{spec.topology_scale}'. "
                "Must be 'campus_lan', 'metro_man', or 'global_wan'."
            )

    def plan(self, spec: NetworkSpec) -> ArchitecturePlan:
        """Execute all NetArchitect stages and return a complete ArchitecturePlan."""
        self.validate_spec(spec)
        media_decisions = evaluate_all_links(spec.links)
        vlsm_plan = allocate_vlsm(spec.root_cidr, spec.subnets)
        routing_decision = decide_routing_and_topology(spec, vlsm_plan)
        cisco_config = generate_cisco_ios_config(spec, media_decisions, vlsm_plan, routing_decision)

        rationale_log: List[str] = []
        for md in media_decisions:
            rationale_log.append(f"[L1/L2 Media] {md.justification}")
        rationale_log.append(f"[L3 VLSM Summary] {vlsm_plan.rationale}")
        for alloc in vlsm_plan.allocations:
            rationale_log.append(f"[L3 Subnet VLAN {alloc.vlan_id}] {alloc.justification}")
        for key, text in routing_decision.justifications.items():
            rationale_log.append(f"[Architecture/{key.upper()}] {text}")

        return ArchitecturePlan(
            spec=spec,
            media_decisions=media_decisions,
            vlsm_plan=vlsm_plan,
            routing_decision=routing_decision,
            rationale_log=rationale_log,
            cisco_ios_config=cisco_config,
        )

    @staticmethod
    def export_plan(plan: ArchitecturePlan, output_dir: str | Path, stem: str) -> tuple[Path, Path]:
        """Write Cisco IOS (.cfg) and structured architectural report (.json) to disk."""
        out_path = Path(output_dir)
        out_path.mkdir(parents=True, exist_ok=True)
        cfg_file = out_path / f"{stem}.cfg"
        json_file = out_path / f"{stem}_report.json"

        cfg_file.write_text(plan.cisco_ios_config, encoding="utf-8")
        json_file.write_text(json.dumps(plan.to_dict(), indent=2), encoding="utf-8")
        return cfg_file, json_file
