"""Shared base for gate opener entities."""

from __future__ import annotations

from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import slugify


class GateEntity(CoordinatorEntity):
    """Entity bound to a gate opener's GateCoordinator data under one key."""

    _attr_has_entity_name = True

    def __init__(self, coordinator, key: str) -> None:
        """Initialize."""
        super().__init__(coordinator)
        device = coordinator.device
        self._attr_unique_id = f"{slugify(device.device_info.serial_no.lower())}_gate_{key}"
        self._attr_device_info = device.hass_device_info()
        self._attr_translation_key = f"gate_{key}"
        self.key = key

    @property
    def gate_status(self) -> str | None:
        """Current gate position: close, halfOpen, open, keepOpen or lock."""
        return (self.coordinator.data or {}).get("status")

    @property
    def value(self):
        """This entity's value in the coordinator data."""
        return (self.coordinator.data or {}).get(self.key)

    async def send(self, cmd: str) -> None:
        """Send a remote control command and refresh state."""
        await self.coordinator.device.gate_command(cmd)
        await self.coordinator.async_request_refresh()
