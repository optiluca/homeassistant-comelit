"""Support for Comelit SimpleHome climate devices."""

from __future__ import annotations

from typing import Any

from homeassistant.components.climate import (
    ClimateEntity,
    ClimateEntityFeature,
    HVACAction,
    HVACMode,
)
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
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
    """Set up Comelit climate devices."""
    coordinator: ComelitHubCoordinator = entry.runtime_data  # type: ignore[assignment]
    added: set[str] = set()

    @callback
    def _check_entities() -> None:
        """Add new climate entities."""
        new_entities = []
        for device_id, data in coordinator.climates.items():
            if device_id not in added:
                added.add(device_id)
                new_entities.append(
                    ComelitClimateEntity(coordinator, device_id, data, entry.entry_id)
                )
        if new_entities:
            async_add_entities(new_entities)

    _check_entities()
    entry.async_on_unload(coordinator.async_add_listener(_check_entities))


class ComelitClimateEntity(ComelitHubBaseEntity, ClimateEntity):
    """Representation of a Comelit climate device."""

    _attr_name = None
    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_hvac_modes = [HVACMode.HEAT, HVACMode.COOL, HVACMode.OFF]
    _attr_supported_features = ClimateEntityFeature.TARGET_TEMPERATURE

    def __init__(
        self,
        coordinator: ComelitHubCoordinator,
        device_id: str,
        data: dict[str, Any],
        config_entry_id: str,
    ) -> None:
        """Initialize the climate device."""
        super().__init__(coordinator, device_id, data["description"], config_entry_id)

    def _get_data(self) -> dict[str, Any] | None:
        """Get current device data."""
        return self.coordinator.climates.get(self._device_id)

    @property
    def hvac_mode(self) -> HVACMode:
        """Return current HVAC mode."""
        data = self._get_data()
        if data and data.get("status"):
            return HVACMode.HEAT if data.get("is_winter_season") else HVACMode.COOL
        return HVACMode.OFF

    @property
    def hvac_action(self) -> HVACAction:
        """Return current HVAC action."""
        data = self._get_data()
        if data and data.get("status"):
            return (
                HVACAction.HEATING
                if data.get("is_winter_season")
                else HVACAction.COOLING
            )
        if data and data.get("is_enabled"):
            return HVACAction.IDLE
        return HVACAction.OFF

    @property
    def target_temperature(self) -> float | None:
        """Return target temperature."""
        data = self._get_data()
        return data.get("target_temperature") if data else None

    @property
    def current_temperature(self) -> float | None:
        """Return current temperature."""
        data = self._get_data()
        return data.get("measured_temperature") if data else None

    @property
    def current_humidity(self) -> float | None:
        """Return current humidity."""
        data = self._get_data()
        return data.get("measured_humidity") if data else None

    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Set target temperature."""
        temperature = kwargs.get(ATTR_TEMPERATURE)
        if temperature is not None:
            await self.coordinator.async_climate_set_temperature(
                self._device_id, temperature
            )
            data = self._get_data()
            if data:
                data["target_temperature"] = temperature
            self.async_write_ha_state()

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Set HVAC mode."""
        await self.coordinator.async_climate_set_mode(self._device_id, hvac_mode)
        self.async_write_ha_state()
