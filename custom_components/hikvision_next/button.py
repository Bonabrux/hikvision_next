"""Platform for gate opener command buttons."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import HikvisionConfigEntry
from .const import GATE_COORDINATOR
from .gate import GateEntity

GATE_BUTTONS = {"trigger": "mdi:gate-arrow-right", "pedestrian": "mdi:walk"}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HikvisionConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add gate opener command buttons."""
    coordinator = entry.runtime_data.coordinators.get(GATE_COORDINATOR)
    if coordinator:
        commands = coordinator.device.capabilities.gate_commands
        async_add_entities(GateButton(coordinator, cmd) for cmd in GATE_BUTTONS if cmd in commands)


class GateButton(GateEntity, ButtonEntity):
    """Send a one-shot remote control command (step-by-step trigger, pedestrian opening)."""

    def __init__(self, coordinator, cmd: str) -> None:
        """Initialize."""
        super().__init__(coordinator, cmd)
        self._attr_icon = GATE_BUTTONS[cmd]

    async def async_press(self) -> None:
        """Send the command."""
        await self.send(self.key)
