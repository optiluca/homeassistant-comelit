"""Support for Comelit Vedo alarm control panels."""

from __future__ import annotations

from typing import Any

from homeassistant.components.alarm_control_panel import (
    AlarmControlPanelEntity,
    AlarmControlPanelEntityFeature,
    AlarmControlPanelState,
)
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
    """Set up Comelit Vedo alarm panels."""
    coordinator: ComelitVedoCoordinator = entry.runtime_data  # type: ignore[assignment]
    added: set[int] = set()

    @callback
    def _check_entities() -> None:
        """Add new alarm entities."""
        new_entities = []
        for area_id, data in coordinator.areas.items():
            if area_id not in added:
                added.add(area_id)
                new_entities.append(
                    ComelitVedoAlarmEntity(
                        coordinator, area_id, data, entry.entry_id
                    )
                )
        if new_entities:
            async_add_entities(new_entities)

    _check_entities()
    entry.async_on_unload(coordinator.async_add_listener(_check_entities))


class ComelitVedoAlarmEntity(ComelitVedoBaseEntity, AlarmControlPanelEntity):
    """Representation of a Comelit Vedo alarm area."""

    _attr_name = None
    _attr_code_arm_required = False
    _attr_supported_features = (
        AlarmControlPanelEntityFeature.ARM_AWAY
        | AlarmControlPanelEntityFeature.ARM_NIGHT
    )

    def __init__(
        self,
        coordinator: ComelitVedoCoordinator,
        area_id: int,
        data: dict[str, Any],
        config_entry_id: str,
    ) -> None:
        """Initialize the alarm panel."""
        super().__init__(coordinator, area_id, data["name"], config_entry_id)

    @property
    def alarm_state(self) -> AlarmControlPanelState | None:
        """Return the alarm state."""
        data = self.coordinator.areas.get(self._area_id)
        if data is None:
            return None
        return data.get("state")

    async def async_alarm_disarm(self, code: str | None = None) -> None:
        """Disarm the alarm."""
        await self.coordinator.async_disarm(self._area_id)
        await self.coordinator.async_request_refresh()

    async def async_alarm_arm_away(self, code: str | None = None) -> None:
        """Arm away."""
        await self.coordinator.async_arm(self._area_id)
        await self.coordinator.async_request_refresh()

    async def async_alarm_arm_night(self, code: str | None = None) -> None:
        """Arm night."""
        await self.coordinator.async_arm_night(self._area_id)
        await self.coordinator.async_request_refresh()
