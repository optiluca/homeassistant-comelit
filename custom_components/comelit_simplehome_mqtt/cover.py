"""Support for Comelit SimpleHome covers."""

from __future__ import annotations

from typing import Any

from homeassistant.components.cover import CoverEntity, CoverEntityFeature
from homeassistant.const import (
    STATE_CLOSED,
    STATE_CLOSING,
    STATE_OPENING,
)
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
    """Set up Comelit covers."""
    coordinator: ComelitHubCoordinator = entry.runtime_data  # type: ignore[assignment]
    added: set[str] = set()

    @callback
    def _check_entities() -> None:
        """Add new cover entities."""
        new_entities = []
        for device_id, data in coordinator.covers.items():
            if device_id not in added:
                added.add(device_id)
                new_entities.append(
                    ComelitCoverEntity(coordinator, device_id, data, entry.entry_id)
                )
        if new_entities:
            async_add_entities(new_entities)

    _check_entities()
    entry.async_on_unload(coordinator.async_add_listener(_check_entities))


class ComelitCoverEntity(ComelitHubBaseEntity, CoverEntity):
    """Representation of a Comelit cover."""

    _attr_name = None
    _attr_supported_features = (
        CoverEntityFeature.OPEN
        | CoverEntityFeature.CLOSE
        | CoverEntityFeature.STOP
        | CoverEntityFeature.SET_POSITION
    )

    def __init__(
        self,
        coordinator: ComelitHubCoordinator,
        device_id: str,
        data: dict[str, Any],
        config_entry_id: str,
    ) -> None:
        """Initialize the cover."""
        super().__init__(coordinator, device_id, data["description"], config_entry_id)

    @property
    def is_closed(self) -> bool | None:
        """Return true if cover is closed."""
        data = self.coordinator.covers.get(self._device_id)
        if data is None:
            return None
        return data.get("state") == STATE_CLOSED

    @property
    def is_opening(self) -> bool:
        """Return true if cover is opening."""
        data = self.coordinator.covers.get(self._device_id)
        return data is not None and data.get("state") == STATE_OPENING

    @property
    def is_closing(self) -> bool:
        """Return true if cover is closing."""
        data = self.coordinator.covers.get(self._device_id)
        return data is not None and data.get("state") == STATE_CLOSING

    @property
    def current_cover_position(self) -> int | None:
        """Return current cover position."""
        data = self.coordinator.covers.get(self._device_id)
        if data is None:
            return None
        position = data.get("position", -1)
        if position == -1:
            return None
        return 100 - position

    async def async_open_cover(self, **kwargs: Any) -> None:
        """Open the cover."""
        await self.coordinator.async_cover_up(self._device_id)
        if self._device_id in self.coordinator.covers:
            self.coordinator.covers[self._device_id]["state"] = STATE_OPENING
        self.async_write_ha_state()

    async def async_close_cover(self, **kwargs: Any) -> None:
        """Close the cover."""
        await self.coordinator.async_cover_down(self._device_id)
        if self._device_id in self.coordinator.covers:
            self.coordinator.covers[self._device_id]["state"] = STATE_CLOSING
        self.async_write_ha_state()

    async def async_stop_cover(self, **kwargs: Any) -> None:
        """Stop the cover."""
        if self.is_opening:
            await self.coordinator.async_cover_down(self._device_id)
        elif self.is_closing:
            await self.coordinator.async_cover_up(self._device_id)

    async def async_set_cover_position(self, **kwargs: Any) -> None:
        """Set cover position."""
        position = kwargs.get("position")
        if position is not None:
            await self.coordinator.async_cover_position(
                self._device_id, 100 - position
            )
