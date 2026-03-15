"""Support for Comelit SimpleHome switches."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import STATE_ON
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import ComelitConfigEntry, ComelitHubCoordinator
from .entity import ComelitHubBaseEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ComelitConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Comelit switches."""
    coordinator: ComelitHubCoordinator = entry.runtime_data  # type: ignore[assignment]
    added: set[str] = set()

    @callback
    def _check_entities() -> None:
        """Add new switch entities."""
        new_entities = []
        for device_id, data in coordinator.switches.items():
            if device_id not in added:
                added.add(device_id)
                new_entities.append(
                    ComelitSwitchEntity(coordinator, device_id, data, entry.entry_id)
                )
        if new_entities:
            async_add_entities(new_entities)

    _check_entities()
    entry.async_on_unload(coordinator.async_add_listener(_check_entities))


class ComelitSwitchEntity(ComelitHubBaseEntity, SwitchEntity):
    """Representation of a Comelit switch."""

    _attr_name = None

    def __init__(
        self,
        coordinator: ComelitHubCoordinator,
        device_id: str,
        data: dict[str, Any],
        config_entry_id: str,
    ) -> None:
        """Initialize the switch."""
        super().__init__(coordinator, device_id, data["description"], config_entry_id)

    @property
    def is_on(self) -> bool:
        """Return true if switch is on."""
        data = self.coordinator.switches.get(self._device_id)
        return data is not None and data.get("state") == STATE_ON

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn the switch on."""
        await self.coordinator.async_switch_on(self._device_id)
        if self._device_id in self.coordinator.switches:
            self.coordinator.switches[self._device_id]["state"] = STATE_ON
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the switch off."""
        await self.coordinator.async_switch_off(self._device_id)
        if self._device_id in self.coordinator.switches:
            self.coordinator.switches[self._device_id]["state"] = "off"
        self.async_write_ha_state()
