"""Support for Comelit Vedo binary sensors (zone motion detection)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import STATE_ON
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import ComelitConfigEntry, ComelitVedoCoordinator
from .entity import ComelitVedoBaseEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ComelitConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Comelit Vedo binary sensors."""
    coordinator: ComelitVedoCoordinator = entry.runtime_data  # type: ignore[assignment]
    added: set[int] = set()

    @callback
    def _check_entities() -> None:
        """Add new binary sensor entities."""
        new_entities = []
        for zone_id, data in coordinator.zones.items():
            if zone_id not in added:
                added.add(zone_id)
                new_entities.append(
                    ComelitVedoBinarySensorEntity(
                        coordinator, zone_id, data, entry.entry_id
                    )
                )
        if new_entities:
            async_add_entities(new_entities)

    _check_entities()
    entry.async_on_unload(coordinator.async_add_listener(_check_entities))


class ComelitVedoBinarySensorEntity(ComelitVedoBaseEntity, BinarySensorEntity):
    """Representation of a Comelit Vedo zone sensor."""

    _attr_name = None
    _attr_device_class = BinarySensorDeviceClass.MOTION

    def __init__(
        self,
        coordinator: ComelitVedoCoordinator,
        zone_id: int,
        data: dict[str, Any],
        config_entry_id: str,
    ) -> None:
        """Initialize the binary sensor."""
        super().__init__(coordinator, zone_id, data["name"], config_entry_id)
        self._zone_id = zone_id

    @property
    def is_on(self) -> bool:
        """Return true if motion detected."""
        data = self.coordinator.zones.get(self._zone_id)
        return data is not None and data.get("state") == STATE_ON
