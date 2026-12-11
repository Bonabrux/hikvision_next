"""Platform for gate opener cover."""

from __future__ import annotations

from typing import Any

from homeassistant.components.cover import CoverDeviceClass, CoverEntity, CoverEntityFeature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import HikvisionConfigEntry
from .const import GATE_COORDINATOR
from .gate import GateEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HikvisionConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add gate opener cover."""
    coordinator = entry.runtime_data.coordinators.get(GATE_COORDINATOR)
    if coordinator and "trigger" in coordinator.device.capabilities.gate_commands:
        async_add_entities([GateCover(coordinator, "cover")])


class GateCover(GateEntity, CoverEntity):
    """Sliding gate, driven by the opener's step-by-step "trigger" input.

    The device only exposes a single trigger (open -> stop -> close -> stop), so open/close
    only send it when the gate is in the opposite end position; a half-open gate gets it on
    close. Use the Trigger button for raw step-by-step control.
    """

    _attr_name = None
    _attr_device_class = CoverDeviceClass.GATE
    _attr_supported_features = CoverEntityFeature.OPEN | CoverEntityFeature.CLOSE

    @property
    def is_closed(self) -> bool | None:
        """Return if the gate is closed."""
        if self.gate_status is None:
            return None
        return self.gate_status in ("close", "lock")

    async def async_open_cover(self, **kwargs: Any) -> None:
        """Open the gate."""
        if self.gate_status == "close":
            await self.send("trigger")

    async def async_close_cover(self, **kwargs: Any) -> None:
        """Close the gate."""
        if self.gate_status in ("open", "halfOpen"):
            await self.send("trigger")
