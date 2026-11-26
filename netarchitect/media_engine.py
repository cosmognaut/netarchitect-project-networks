"""L1/L2 Physical Media & Transceiver Decision Engine with Physics & Optical Budgets."""

from __future__ import annotations

from typing import List, Optional

from .exceptions import InvalidParameterError, PhysicalDistanceViolationError
from .models import LinkSpec, MediaDecision, OpticalBudget

# IEEE 802.3 physical distance thresholds (in meters)
COPPER_MAX_DISTANCE_M = 100.0
MMF_OM4_MAX_DISTANCE_M = 400.0
SMF_LR_MAX_DISTANCE_M = 10_000.0
SMF_ER_MAX_DISTANCE_M = 40_000.0
SMF_ZR_MAX_DISTANCE_M = 80_000.0


def _compute_optical_budget(
    distance_m: float,
    wavelength_nm: int,
    attenuation_db_per_km: float,
    power_budget_db: float,
    connectors: int = 2,
    splices: int = 2,
) -> OpticalBudget:
    """Compute fiber optic link power budget (dB) using ITU-T G.652/TIA-568 parameters."""
    distance_km = distance_m / 1000.0
    fiber_loss = round(distance_km * attenuation_db_per_km, 2)
    # 0.75 dB per mated connector pair + 0.1 dB per fusion splice
    passive_loss = round(connectors * 0.75 + splices * 0.10, 2)
    total_loss = round(fiber_loss + passive_loss, 2)
    margin = round(power_budget_db - total_loss, 2)
    return OpticalBudget(
        wavelength_nm=wavelength_nm,
        attenuation_db_per_km=attenuation_db_per_km,
        fiber_loss_db=fiber_loss,
        connector_and_splice_loss_db=passive_loss,
        total_loss_db=total_loss,
        power_budget_db=power_budget_db,
        margin_db=margin,
    )


def evaluate_link(link: LinkSpec) -> MediaDecision:
    """Evaluate a single physical link and return an explainable L1/L2 recommendation.

    Enforces IEEE 802.3an (Cat6a <= 100m), IEEE 802.3ae (OM4 MMF 101-400m),
    and IEEE 802.3ae/ITU-T G.652 (OS2 SMF > 400m) physical constraints.
    """
    if link.distance_m <= 0:
        raise InvalidParameterError(
            f"Link '{link.name}' has invalid distance {link.distance_m}m; distance must be > 0."
        )
    if link.bandwidth_gbps <= 0:
        raise InvalidParameterError(
            f"Link '{link.name}' has invalid bandwidth {link.bandwidth_gbps} Gbps; must be > 0."
        )

    req = (link.requested_media or "").strip().lower()
    if req not in ("", "auto", "copper", "cat6a", "mmf", "om4", "smf", "os2"):
        raise InvalidParameterError(
            f"Link '{link.name}' specifies unsupported media '{link.requested_media}'. "
            "Valid values: auto, copper, mmf, smf."
        )

    # Hard boundary enforcement: Copper > 100m raises PhysicalDistanceViolationError
    if req in ("copper", "cat6a") and link.distance_m > COPPER_MAX_DISTANCE_M:
        recommended = (
            "OM4 Multimode Fiber (10GBASE-SR)"
            if link.distance_m <= MMF_OM4_MAX_DISTANCE_M
            else "OS2 Single-Mode Fiber (10GBASE-LR/ER)"
        )
        raise PhysicalDistanceViolationError(
            f"PhysicalDistanceViolationError on link '{link.name}': Copper requested for "
            f"{link.distance_m:.1f}m exceeds the 100m IEEE 802.3an (10GBASE-T) / TIA-568 "
            f"horizontal channel limit. Signal attenuation, insertion loss, and Alien Crosstalk "
            f"(ANEXT) will cause severe bit-error rates and link flap. "
            f"Recommended alternative: {recommended}.",
            link_name=link.name,
            distance_m=link.distance_m,
            requested_media=link.requested_media or "copper",
            max_supported_m=COPPER_MAX_DISTANCE_M,
            recommended_alternative=recommended,
        )

    # Hard boundary enforcement: MMF > 400m raises PhysicalDistanceViolationError
    if req in ("mmf", "om4") and link.distance_m > MMF_OM4_MAX_DISTANCE_M:
        raise PhysicalDistanceViolationError(
            f"PhysicalDistanceViolationError on link '{link.name}': OM4 Multimode Fiber "
            f"requested for {link.distance_m:.1f}m exceeds the 400m modal dispersion limit "
            f"of 10GBASE-SR at 850nm (4700 MHz·km EMB). Inter-symbol interference will "
            f"degrade optical signal-to-noise ratio beyond receiver sensitivity. "
            f"Recommended alternative: OS2 Single-Mode Fiber (10GBASE-LR/ER).",
            link_name=link.name,
            distance_m=link.distance_m,
            requested_media=link.requested_media or "mmf",
            max_supported_m=MMF_OM4_MAX_DISTANCE_M,
            recommended_alternative="OS2 Single-Mode Fiber (10GBASE-LR/ER)",
        )

    redundancy_protocol = (
        "LACP (IEEE 802.3ad) Dual-Link Port-Channel"
        if link.redundant
        else "Single-Link (No L2 Aggregation)"
    )
    poe_standard: Optional[str] = None
    optical_budget: Optional[OpticalBudget] = None

    # Rule 1: Run <= 100m (LAN Access) -> Cat6a (10GBASE-T)
    if link.distance_m <= COPPER_MAX_DISTANCE_M and req not in ("mmf", "om4", "smf", "os2"):
        media_type = "Cat6a Shielded Twisted Pair (S/FTP)"
        transceiver = "10GBASE-T (RJ-45 Copper)"
        ieee_standard = "IEEE 802.3an / TIA-568-C.2"
        if link.poe_required:
            poe_standard = "PoE+ (IEEE 802.3at, 30W per port)"
        poe_note = (
            " Supports PoE+ (IEEE 802.3at) power delivery up to 30W for Wireless APs."
            if link.poe_required
            else ""
        )
        justification = (
            f"Selected Cat6a (10GBASE-T) for '{link.name}' because run distance "
            f"({link.distance_m:.0f}m) is within the 100m IEEE 802.3an copper attenuation "
            f"and Alien Crosstalk (ANEXT) limit, delivering {link.bandwidth_gbps:g} Gbps "
            f"cost-effectively without optical transceivers.{poe_note}"
        )

    # Rule 2: Run 101m - 400m (Campus Backbone) -> OM4 MMF (10GBASE-SR)
    elif link.distance_m <= MMF_OM4_MAX_DISTANCE_M and req not in ("smf", "os2"):
        media_type = "OM4 50/125µm Multimode Fiber (MMF)"
        transceiver = "10GBASE-SR (SFP+ 850nm VCSEL)"
        ieee_standard = "IEEE 802.3ae (Clause 52)"
        optical_budget = _compute_optical_budget(
            distance_m=link.distance_m,
            wavelength_nm=850,
            attenuation_db_per_km=3.0,
            power_budget_db=7.3,
        )
        justification = (
            f"Selected OM4 Multimode Fiber (10GBASE-SR) for '{link.name}' because link distance "
            f"({link.distance_m:.0f}m) exceeds the 100m Cat6a copper limit while remaining within "
            f"OM4's 400m 850nm modal dispersion reach (4700 MHz·km EMB). "
            f"Computed optical loss: {optical_budget.total_loss_db} dB vs "
            f"{optical_budget.power_budget_db} dB budget (margin: +{optical_budget.margin_db} dB)."
        )

    # Rule 3: Run > 400m (MAN / WAN) -> OS2 SMF (10GBASE-LR / ER / Carrier WAN)
    else:
        distance_km = link.distance_m / 1000.0
        if link.distance_m <= SMF_LR_MAX_DISTANCE_M:
            media_type = "OS2 9/125µm Single-Mode Fiber (SMF)"
            transceiver = "10GBASE-LR (SFP+ 1310nm DFB Laser)"
            ieee_standard = "IEEE 802.3ae (Clause 52) / ITU-T G.652.D"
            optical_budget = _compute_optical_budget(
                distance_m=link.distance_m,
                wavelength_nm=1310,
                attenuation_db_per_km=0.35,
                power_budget_db=9.4,
            )
            justification = (
                f"Selected OS2 Single-Mode Fiber (10GBASE-LR) for '{link.name}' because link "
                f"distance ({distance_km:.2f} km / {link.distance_m:.0f}m) exceeds the 400m "
                f"attenuation and modal dispersion limit of OM4 Multimode Fiber while staying "
                f"within 10GBASE-LR's 10 km reach at 1310nm. Optical loss: "
                f"{optical_budget.total_loss_db} dB against {optical_budget.power_budget_db} dB "
                f"power budget (margin: +{optical_budget.margin_db} dB)."
            )
        elif link.distance_m <= SMF_ER_MAX_DISTANCE_M:
            media_type = "OS2 9/125µm Single-Mode Fiber (SMF)"
            transceiver = "10GBASE-ER (SFP+ 1550nm EML Laser)"
            ieee_standard = "IEEE 802.3ae (Clause 52) / ITU-T G.652.D"
            optical_budget = _compute_optical_budget(
                distance_m=link.distance_m,
                wavelength_nm=1550,
                attenuation_db_per_km=0.22,
                power_budget_db=15.0,
            )
            justification = (
                f"Selected OS2 Single-Mode Fiber (10GBASE-ER) for '{link.name}' because link "
                f"distance ({distance_km:.2f} km) exceeds both OM4 MMF (400m) and 10GBASE-LR "
                f"(10 km) attenuation limits. Operating in the 1550nm C-band reduces fiber "
                f"attenuation to 0.22 dB/km (total loss: {optical_budget.total_loss_db} dB vs "
                f"{optical_budget.power_budget_db} dB budget; margin: +{optical_budget.margin_db} dB)."
            )
        elif link.distance_m <= SMF_ZR_MAX_DISTANCE_M:
            media_type = "OS2 9/125µm Single-Mode Fiber (SMF)"
            transceiver = "10GBASE-ZR (SFP+ 1550nm Long-Haul)"
            ieee_standard = "MSA 10GBASE-ZR / ITU-T G.652.D"
            optical_budget = _compute_optical_budget(
                distance_m=link.distance_m,
                wavelength_nm=1550,
                attenuation_db_per_km=0.22,
                power_budget_db=23.0,
            )
            justification = (
                f"Selected OS2 Single-Mode Fiber (10GBASE-ZR) for '{link.name}' because link "
                f"distance ({distance_km:.2f} km) exceeds the 40 km 10GBASE-ER optical budget. "
                f"10GBASE-ZR provides a 23.0 dB optical budget at 1550nm (total loss: "
                f"{optical_budget.total_loss_db} dB; margin: +{optical_budget.margin_db} dB)."
            )
        else:
            media_type = "OS2 SMF Carrier Hand-off + Managed WAN / IPsec Overlay"
            transceiver = "10GBASE-LR Carrier Demarc + IKEv2 IPsec Tunnel"
            ieee_standard = "ITU-T G.652.D / MEF 6.2 / RFC 7296"
            optical_budget = _compute_optical_budget(
                distance_m=2_000.0,  # Local loop demarc hand-off (2 km)
                wavelength_nm=1310,
                attenuation_db_per_km=0.35,
                power_budget_db=9.4,
            )
            justification = (
                f"Selected OS2 Single-Mode Fiber carrier hand-off with Encrypted IPsec/MPLS WAN "
                f"transport for '{link.name}' because inter-city distance ({distance_km:.0f} km) "
                f"far exceeds direct dark-fiber optical reach (80 km ZR limit), requiring carrier "
                f"optical regeneration (DWDM) and encrypted L3 WAN tunneling."
            )

    return MediaDecision(
        link_name=link.name,
        role=link.role,
        distance_m=link.distance_m,
        bandwidth_gbps=link.bandwidth_gbps,
        media_type=media_type,
        transceiver=transceiver,
        ieee_standard=ieee_standard,
        redundancy_protocol=redundancy_protocol,
        poe_standard=poe_standard,
        optical_budget=optical_budget,
        justification=justification,
    )


def evaluate_all_links(links: List[LinkSpec]) -> List[MediaDecision]:
    """Evaluate all links in a network specification."""
    if not links:
        raise InvalidParameterError("At least one physical link must be specified.")
    return [evaluate_link(link) for link in links]
