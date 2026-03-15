"""Support for Comelit SimpleHome lights."""

from __future__ import annotations

from typing import Any

from homeassistant.components.light import ATTR_BRIGHTNESS, ColorMode, LightEntity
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
    """Set up Comelit lights."""
    coordinator: ComelitHubCoordinator = entry.runtime_data  # type: ignore[assignment]
    added: set[str] = set()

    @callback
    def _check_entities() -> None:
        """Add new light entities."""
        new_entities = []
        for device_id, data in coordinator.lights.items():
            if device_id not in added:
                added.add(device_id)
                new_entities.append(
                    ComelitLightEntity(coordinator, device_id, data, entry.entry_id)
                )
        if new_entities:
            async_add_entities(new_entities)

    _check_entities()
    entry.async_on_unload(coordinator.async_add_listener(_check_entities))


class ComelitLightEntity(ComelitHubBaseEntity, LightEntity):
    """Representation of a Comelit light."""

    _attr_name = None

    def __init__(
        self,
        coordinator: ComelitHubCoordinator,
        device_id: str,
        data: dict[str, Any],
        config_entry_id: str,
    ) -> None:
        """Initialize the light."""
        super().__init__(coordinator, device_id, data["description"], config_entry_id)
        self._is_dimmable = data.get("is_dimmable", False)

        if self._is_dimmable:
            self._attr_color_mode = ColorMode.BRIGHTNESS
            self._attr_supported_color_modes = {ColorMode.BRIGHTNESS}
        else:
            self._attr_color_mode = ColorMode.ONOFF
            self._attr_supported_color_modes = {ColorMode.ONOFF}

    @property
    def is_on(self) -> bool:
        """Return true if light is on."""
        data = self.coordinator.lights.get(self._device_id)
        return data is not None and data.get("state") == STATE_ON

    @property
    def brightness(self) -> int | None:
        """Return the brightness."""
        if not self._is_dimmable:
            return None
        data = self.coordinator.lights.get(self._device_id)
        return data.get("brightness") if data else None

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn the light on."""
        brightness = kwargs.get(ATTR_BRIGHTNESS)
        await self.coordinator.async_light_on(self._device_id, brightness)
        # Optimistic update
        if self._device_id in self.coordinator.lights:
            self.coordinator.lights[self._device_id]["state"] = STATE_ON
            if brightness is not None:
                self.coordinator.lights[self._device_id]["brightness"] = brightness
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the light off."""
        await self.coordinator.async_light_off(self._device_id)
        if self._device_id in self.coordinator.lights:
            self.coordinator.lights[self._device_id]["state"] = "off"
        self.async_write_ha_state()
