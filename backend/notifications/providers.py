from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class VerifiedDelivery:
    provider_reference: str


class OfficialMessagingProvider(Protocol):
    """Contract for separately configured official WhatsApp Business or SMS providers."""

    def send_to_consented_recipient(self, phone: str, message: str) -> str:
        ...

    def verify_delivery(self, event: bytes, signature: str) -> VerifiedDelivery | None:
        ...


# No providers are registered. Manual click-to-chat never calls this interface.
