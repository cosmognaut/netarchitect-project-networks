"""Command-Line Interface for NetArchitect."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .engine import NetArchitectEngine
from .exceptions import NetArchitectError
from .presets import get_preset, list_presets, load_spec_from_json
from .server import run_server


def _print_summary(plan) -> None:
    print("=" * 78)
    print(f"NETARCHITECT PLAN: {plan.spec.project_name}")
    print("=" * 78)
    print(f"Topology Tier : {plan.routing_decision.topology_tier}")
    print(f"L3 Routing    : {plan.routing_decision.l3_routing_protocol}")
    print(f"Failover      : {plan.routing_decision.failover_mechanism}")
    if plan.routing_decision.qos_profile:
        print(f"QoS Profile   : {plan.routing_decision.qos_profile}")
    print(f"VLSM Root     : {plan.vlsm_plan.root_cidr} | Summary: {plan.vlsm_plan.summary_cidr_recommendation}")
    print(f"VLSM Efficiency: {plan.vlsm_plan.overall_utilization_pct:.2f}% | Zero Overlap: {plan.vlsm_plan.overlap_verified}")
    print("\n--- L1/L2 MEDIA DECISIONS ---")
    for md in plan.media_decisions:
        print(f"  * {md.link_name} ({md.distance_m:g}m) -> {md.media_type} [{md.transceiver}]")
        print(f"    Rationale: {md.justification}")
    print("\n--- BITWISE VLSM SUBNET ALLOCATIONS ---")
    for a in plan.vlsm_plan.allocations:
        print(
            f"  * VLAN {a.vlan_id:<4} {a.name:<28} {a.cidr:<18} GW:{a.default_gateway:<15} "
            f"WC:{a.wildcard_mask:<15} Util:{a.utilization_pct:5.1f}%"
        )
    print("\n--- ARCHITECTURAL JUSTIFICATIONS ---")
    for k, v in plan.routing_decision.justifications.items():
        print(f"  [{k.upper()}] {v}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="netarchitect",
        description="NetArchitect: Algorithmic Network Planning & Self-Explaining Architecture Engine (CIC-307)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("list-presets", help="List built-in enterprise network presets")

    p_run = sub.add_parser("run", help="Run NetArchitect on a preset or custom JSON file")
    group = p_run.add_mutually_exclusive_group(required=True)
    group.add_argument("--preset", choices=list_presets(), help="Built-in preset profile ID")
    group.add_argument("--input", type=str, help="Path to custom JSON network specification")
    p_run.add_argument("--export-dir", type=str, help="Directory to export .cfg and _report.json")
    p_run.add_argument("--json", action="store_true", help="Print full JSON report to stdout")
    p_run.add_argument("--show-config", action="store_true", help="Print generated Cisco IOS config")

    p_exp = sub.add_parser("export-all", help="Export Cisco IOS configs & reports for all 3 presets")
    p_exp.add_argument("--output-dir", type=str, default="exports", help="Target directory")

    p_srv = sub.add_parser("serve", help="Launch interactive NetArchitect Web Dashboard & API")
    p_srv.add_argument("--host", type=str, default="127.0.0.1", help="Bind host (default 127.0.0.1)")
    p_srv.add_argument("--port", type=int, default=8000, help="Bind port (default 8000)")

    args = parser.parse_args(argv)
    engine = NetArchitectEngine()

    try:
        if args.command == "list-presets":
            for pid in list_presets():
                spec = get_preset(pid)
                print(f"- {pid:<12} : {spec.project_name} (Root: {spec.root_cidr})")
            return 0

        if args.command == "run":
            spec = get_preset(args.preset) if args.preset else load_spec_from_json(args.input)
            plan = engine.plan(spec)
            if args.json:
                print(json.dumps(plan.to_dict(), indent=2))
            else:
                _print_summary(plan)
                if args.show_config:
                    print("\n" + plan.cisco_ios_config)
            if args.export_dir:
                stem = f"profile_{spec.profile_id}" if args.preset else Path(args.input).stem
                cfg_f, json_f = engine.export_plan(plan, args.export_dir, stem)
                print(f"\nExported Cisco IOS config : {cfg_f}")
                print(f"Exported JSON report      : {json_f}")
            return 0

        if args.command == "export-all":
            mapping = {
                "campus_lan": "profile1_campus_lan",
                "metro_man": "profile2_metro_man",
                "global_wan": "profile3_global_wan",
            }
            for pid, stem in mapping.items():
                plan = engine.plan(get_preset(pid))
                cfg_f, json_f = engine.export_plan(plan, args.output_dir, stem)
                print(f"Exported {pid:<11} -> {cfg_f} & {json_f}")
            return 0

        if args.command == "serve":
            run_server(host=args.host, port=args.port)
            return 0

    except NetArchitectError as exc:
        print(f"ERROR [{exc.__class__.__name__}]: {exc}", file=sys.stderr)
        return 2

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
