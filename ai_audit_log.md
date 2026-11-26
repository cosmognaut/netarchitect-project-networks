# AI Code Audit & Defense Log (`ai_audit_log.md`)

**Course:** Computer Networks (`CIC-307`) — Mini Project: *NetArchitect*  
**Student:** Ishuman Chaudhary | **Roll No.:** 05414812724 | **Section:** 5C123  
**Institution:** Maharaja Agrasen Institute of Technology (MAIT), New Delhi  

---

## Overview

In accordance with the **CIC-307 AI-Assisted Development & Academic Integrity Protocol**, generative AI was used to scaffold initial modules while all algorithmic boundary checks, bitwise subnetting math, optical link budgets, and Cisco IOS security configurations were audited and validated independently. Below are **three concrete AI-generated networking bugs** caught during code review and unit testing, complete with packet-flow impact analysis and verified fixes.

---

## Incident 1: Bitwise Wildcard Mask Sign-Extension & Unaligned VLSM Overlap Bug

### 1. Prompt Used
> "Write a Python function using pure bitwise operators to allocate VLSM subnets from a root CIDR block and compute Cisco IOS OSPF wildcard masks without using the `ipaddress` module."

### 2. Buggy AI-Generated Code
```python
def prefix_to_wildcard_buggy(prefix: int) -> str:
    mask = (0xFFFFFFFF << (32 - prefix)) & 0xFFFFFFFF
    wildcard = ~mask  # BUG 1: Python ints are arbitrary-precision signed; ~mask is NEGATIVE!
    return f"{(wildcard >> 24) & 0xFF}.{(wildcard >> 16) & 0xFF}.{(wildcard >> 8) & 0xFF}.{wildcard & 0xFF}"

def allocate_vlsm_buggy(root_net: int, host_list: list[int]):
    cursor = root_net
    allocations = []
    # BUG 2: Iterates in unsorted user order without aligning cursor to block_size!
    for hosts in host_list:
        bits = (hosts + 2 - 1).bit_length()
        block = 1 << bits
        allocations.append((cursor, 32 - bits))
        cursor += block
    return allocations
```

### 3. Technical Diagnosis & Packet-Flow Analysis
1. **Unaligned CIDR Block Overlap (Critical L3 Routing Failure):**  
   Suppose a user requests `[30, 500]` hosts from `10.10.0.0/20` (unsorted).
   - Subnet A (`30` hosts) needs `/26` (`block_size = 64`), allocated `10.10.0.0/26` (`10.10.0.0 – 10.10.0.63`). `cursor` advances to `10.10.0.64`.
   - Subnet B (`500` hosts) needs `/23` (`block_size = 512`), starting at `10.10.0.64`. Because `10.10.0.64 % 512 != 0`, when Cisco IOS parses `ip address 10.10.0.65 255.255.254.0`, the router masks it with `0xFFFFFE00` and resolves the network as **`10.10.0.0/23`** (`10.10.0.0 – 10.10.1.255`) — completely overlapping Subnet A!
   - **Packet-Flow Impact:** A host at `10.10.0.10` (VLAN 10) sending a packet to `10.10.0.80` (VLAN 20) triggers an ARP lookup on the wrong broadcast domain, or causes the multilayer switch to reject the SVI configuration with `% 10.10.0.0 overlaps with Vlan10`, blackholing inter-VLAN traffic.
2. **Signed Integer Inversion (`~mask`):**  
   In Python, `~0xFFFFFF00` evaluates to `-4294967041` (`-0xFFFFFF01`). Although `& 0xFF` masks individual bytes during formatting, any downstream integer comparison (such as `broadcast = network | wildcard`) produces a **negative integer**, breaking `subnet_broadcast > root_broadcast` exhaustion checks!

### 4. Verified Fix (`netarchitect/vlsm_engine.py`)
- Mask bitwise inversion explicitly to unsigned 32-bit: `(~mask) & 0xFFFFFFFF`.
- Sort host requests descending (`key=lambda r: (-r.hosts_required, r.vlan_id)`), enforce bitwise block alignment (`if cursor % block_size != 0: cursor = ((cursor // block_size) + 1) * block_size`), and run an automated `verify_no_overlaps()` check across every returned allocation.
- **Validation:** Verified by `tests/test_vlsm_engine.py::TestVLSMEngine::test_unsorted_inputs_produce_aligned_non_overlapping_subnets` and `test_wildcard_masks_across_edge_prefixes`.

---

## Incident 2: Unconstrained Switchport Trunk (`allowed vlan all`) & Missing BPDU Guard

### 1. Prompt Used
> "Generate Cisco IOS switch configuration templates for 802.1Q trunk links and access ports for the Campus LAN profile."

### 2. Buggy AI-Generated Code
```ios
interface Port-channel1
 switchport trunk encapsulation dot1q
 switchport mode trunk
 switchport trunk allowed vlan all
!
interface range FastEthernet0/1 - 20
 switchport mode access
 switchport access vlan 10
 spanning-tree portfast
```

### 3. Technical Diagnosis & Packet-Flow Analysis
1. **Unconstrained Trunk (`switchport trunk allowed vlan all`) + Missing `switchport nonegotiate`:**  
   Permitting all 4,094 VLANs across trunks — including Management VLAN 99 and default Native VLAN 1 — expands every broadcast domain across every switch uplink and leaves DTP (Dynamic Trunking Protocol) enabled.
   - **Packet-Flow Impact:** An attacker on an access port can inject a double-tagged 802.1Q frame (outer tag = Native VLAN 1, inner tag = Management VLAN 99). The first switch strips the outer native tag and forwards the inner VLAN 99 frame across the unconstrained trunk straight into the OOB Management SVI.
2. **PortFast Without BPDU Guard:**  
   Enabling `spanning-tree portfast` without `spanning-tree bpduguard enable` bypasses Listening/Learning STP states on access ports. If a user plugs a rogue switch or loops a patch cable into `Fa0/5`, incoming BPDUs can trigger an STP Root Bridge re-election or transient Layer-2 broadcast storm that saturates the campus core.

### 4. Verified Fix (`netarchitect/config_generator.py`)
- Explicitly prune trunks to only the allocated VLAN IDs: `switchport trunk allowed vlan <exact_vlan_csv>` and disable DTP with `switchport nonegotiate`.
- Enforce both global `spanning-tree portfast bpduguard default` and per-interface `spanning-tree bpduguard enable` on access ports.
- **Validation:** Verified by `tests/test_config_and_api.py::TestConfigGenerator::test_no_unconstrained_trunk_allowed_vlan_all` and `test_bpduguard_enabled_on_access_ports`.

---

## Incident 3: Incorrect Optical Link Budget & 10GBASE-LR Overreach on 34 km Metro MAN Link

### 1. Prompt Used
> "Implement the L1 physical media selector for NetArchitect: Cat6a up to 100m, OM4 MMF up to 400m, and OS2 SMF 10GBASE-LR for links longer than 400m."

### 2. Buggy AI-Generated Code
```python
def select_media_buggy(distance_m: float):
    if distance_m <= 100:
        return "Cat6a", "10GBASE-T"
    elif distance_m <= 400:
        return "OM4 MMF", "10GBASE-SR"
    else:
        return "OS2 SMF", "10GBASE-LR"  # BUG: 10GBASE-LR only reaches 10 km!
```

### 3. Technical Diagnosis & Optical Power Budget Analysis
Profile 2 (Metro MAN) includes remote FinTech Colo and DR links spanning **22 km** and **34 km**.
- `10GBASE-LR` (1310 nm DFB laser, IEEE 802.3ae) has a maximum reach of **10 km** and an optical power budget of **9.4 dB** (fiber attenuation `0.35 dB/km` at 1310 nm).
- At **34 km**:
  - Fiber attenuation alone = `34 km × 0.35 dB/km = 11.90 dB`.
  - Plus 2 mated connectors (`1.50 dB`) + 2 splices (`0.20 dB`) = **`13.60 dB` total loss**.
  - Link margin = `9.4 dB − 13.60 dB = −4.20 dB` (**negative margin → complete physical-layer link failure**; receiver sees optical power below sensitivity threshold, resulting in `LOS` / 100% frame drops).

### 4. Verified Fix (`netarchitect/media_engine.py`)
- Partitioned OS2 SMF selection by exact IEEE 802.3ae / MSA optical reach and added explicit dB power-budget calculation (`_compute_optical_budget()`):
  - `401 m – 10 km` → `10GBASE-LR` (1310 nm, `0.35 dB/km`, `9.4 dB` budget)
  - `10 km – 40 km` → `10GBASE-ER` (1550 nm, `0.22 dB/km`, `15.0 dB` budget → at 34 km: `7.48 + 1.70 = 9.18 dB` loss, **`+5.82 dB` positive margin**)
  - `40 km – 80 km` → `10GBASE-ZR` (1550 nm, `23.0 dB` budget)
  - `> 80 km` → Carrier OS2 SMF demarc hand-off + Managed WAN / IPsec overlay.
- **Validation:** Verified by `tests/test_media_engine.py::TestMediaEngine::test_metro_man_34km_selects_er_with_positive_margin`.

---

## Generative Artificial Intelligence Disclosure Form (MAIT Policy)

| Disclosure Field | Student Response & Declarations |
| :--- | :--- |
| **Automated Tool Utilized** | Gemini (AI Coding Assistant) |
| **Specific Purpose of Use** | Initial scaffolding of Python modules, CLI argument parser, Web Dashboard HTML/CSS layout, and draft Cisco IOS templates. |
| **Extent of Interaction** | Moderate — used for boilerplate scaffolding and drafting, followed by manual engineering audit of bitwise VLSM math, IEEE optical budgets, and IOS security hygiene. |
| **Verification Methodology** | Independently verified all bitwise subnet masks, wildcard masks, overlap invariants, optical dB budgets, and Cisco IOS syntax via automated unit tests (`python3 -m unittest` / `pytest`) covering boundary conditions, plus manual review of exported `.cfg` files against RFC 2328, RFC 4271, RFC 4632, and IEEE 802.3an/ae standards. |
| **Student Affirmation Statement** | I affirm that I have independently verified all technical content and accept full responsibility for the accuracy and integrity of the submitted work. |
