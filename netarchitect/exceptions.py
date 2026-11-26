"""Custom domain exceptions for NetArchitect boundary and validation checks."""


class NetArchitectError(Exception):
    """Base exception for all NetArchitect algorithmic and validation errors."""


class InvalidParameterError(NetArchitectError):
    """Raised when user-supplied network parameters violate domain constraints."""


class PhysicalDistanceViolationError(NetArchitectError):
    """Raised when a requested physical medium exceeds its IEEE/TIA distance or optical limit."""

    def __init__(
        self,
        message: str,
        *,
        link_name: str = "",
        distance_m: float = 0.0,
        requested_media: str = "",
        max_supported_m: float = 0.0,
        recommended_alternative: str = "",
    ) -> None:
        super().__init__(message)
        self.link_name = link_name
        self.distance_m = distance_m
        self.requested_media = requested_media
        self.max_supported_m = max_supported_m
        self.recommended_alternative = recommended_alternative


class AddressSpaceExhaustionError(NetArchitectError):
    """Raised when requested VLSM subnets exceed the available root IPv4 CIDR block."""

    def __init__(
        self,
        message: str,
        *,
        root_cidr: str = "",
        total_available_addresses: int = 0,
        total_required_addresses: int = 0,
    ) -> None:
        super().__init__(message)
        self.root_cidr = root_cidr
        self.total_available_addresses = total_available_addresses
        self.total_required_addresses = total_required_addresses
