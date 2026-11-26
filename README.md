# NetArchitect — Recommendation & Config Engine

**Course:** Computer Networks (`CIC-307`) Mini-Project

NetArchitect is an algorithmic enterprise network planning and self-explaining architecture engine. Given preset or custom JSON parameters, it enforces IEEE/TIA physical-layer physics, computes non-overlapping IPv4 subnets using pure bitwise VLSM arithmetic, selects L2/L3 routing and resiliency protocols, explains every decision with RFC/IEEE justifications, and exports copy-paste-ready Cisco IOS configurations for Packet Tracer and GNS3.

## Features

- **3 Enterprise Presets + Custom JSON Ingestion:**
  - **Profile 1 — Campus LAN:** 3 buildings (`<400m`), 1,600 endpoints + PoE APs, Cat6a vs OM4 MMF, 802.1Q VLANs, RSTP, Single-Area OSPF (Area 0).
  - **Profile 2 — Metro MAN:** HQ + 2 remote FinTech Colo/DR sites (22 km & 34 km), 450 users, OS2 SMF (`10GBASE-ER`), EVPL, sub-5ms DiffServ LLQ QoS, HSRP dual-homed failover.
  - **Profile 3 — Global WAN:** 4 cities + Cloud VPC, 2,000 IoT/scanners, IPsec IKEv2 (AES-256-GCM), Multi-Area OSPF + eBGP, CIDR route summarization.
- **L1/L2 Media & Optical Link Budget Engine:** Enforces `<=100m` Cat6a (`10GBASE-T`), `101-400m` OM4 MMF (`10GBASE-SR`), and `>400m` OS2 SMF (`10GBASE-LR/ER/ZR` + carrier WAN) with dB power-budget margins and strict `PhysicalDistanceViolationError` checks.
- **Pure Bitwise VLSM Allocator:** Largest-first descending allocation, unsigned 32-bit bitwise mask/wildcard computation (`~mask & 0xFFFFFFFF`), automatic block alignment, zero-overlap verification, and `AddressSpaceExhaustionError` enforcement.
- **Cisco IOS Config Generator:** Generates Packet Tracer / GNS3 ready configurations for Core Multilayer Switches, Edge/WAN Routers, SVIs, HSRP, pruned 802.1Q trunks, BPDU Guard, OSPF, eBGP, QoS LLQ, IPsec IKEv2, and Extended ACLs.
- **Zero-Dependency CLI & Interactive Web Dashboard:** Runs with Python 3.10+ standard library only (no heavy dependencies), plus Docker support for one-click cloud hosting (Render / Railway / Fly.io).

## Quick Start

### 1. Run the Unit Test Suite
```bash
# Zero-dependency standard library runner:
python3 -m unittest discover -s tests -v

# Or with pytest (if installed):
pytest -v
```

### 2. Use the CLI
```bash
# List built-in presets
python3 -m netarchitect list-presets

# Run a preset and view rationale + Cisco IOS config
python3 -m netarchitect run --preset campus_lan --show-config

# Run a custom JSON specification
python3 -m netarchitect run --input presets/custom_example.json --export-dir exports/

# Regenerate all 3 verification exports (exports/*.cfg and *_report.json)
python3 -m netarchitect export-all --output-dir exports
```

### 3. Launch the Interactive Web Dashboard
```bash
python3 -m netarchitect serve --host 127.0.0.1 --port 8000
```
Then open `http://127.0.0.1:8000` in your browser to switch between presets, edit custom JSON parameters, test boundary error triggers, and download `.cfg` files.

## Pushing to GitHub

After downloading and extracting this folder locally:
```bash
cd netarchitect-cn-project
git init
git add .
git commit -m "Initial commit: NetArchitect CIC-307 Computer Networks Mini-Project"
git branch -M main
git remote add origin https://github.com/<your-username>/netarchitect-cn-project.git
git push -u origin main
```

## Repository Structure

```text
netarchitect-cn-project/
├── netarchitect/          # Core Python package (media, bitwise VLSM, routing, IOS config, CLI, server)
├── web/                   # Interactive Web Dashboard UI (index.html)
├── presets/               # JSON specifications for all 3 profiles + custom example
├── exports/               # Pre-generated Cisco IOS (.cfg) & JSON reports for Packet Tracer / GNS3
├── tests/                 # Automated unit test suite (distance, exhaustion, wildcards, configs, API)
├── ai_audit_log.md        # Mandatory AI Code Audit & Defense Report + MAIT AI Disclosure Form
├── Dockerfile             # Container definition for cloud hosting
├── pyproject.toml         # Package metadata & pytest config
└── requirements.txt       # Optional dev dependency (pytest)
```
