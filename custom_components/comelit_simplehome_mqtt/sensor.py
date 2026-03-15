"""Support for Comelit SimpleHome sensors."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import UnitOfPower, UnitOfTemperature, PERCENTAGE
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
    """Set up Comelit sensors."""
    coordinator: ComelitHubCoordinator = entry.runtime_data  # type: ignore[assignment]
    added: set[str] = set()

    @callback
    def _check_entities() -> None:
        """Add new sensor entities."""
        new_entities = []
        for sensor_key, data in coordinator.sensors.items():
            if sensor_key not in added:
                added.add(sensor_key)
                new_entities.append(
                    ComelitSensorEntity(
                        coordinator, sensor_key, data, entry.entry_id
                    )
                )
        if new_entities:
            async_add_entities(new_entities)

    _check_entities()
    entry.async_on_unload(coordinator.async_add_listener(_check_entities))


class ComelitSensorEntity(ComelitHubBaseEntity, SensorEntity):
    """Representation of a Comelit sensor."""

    def __init__(
        self,
        coordinator: ComelitHubCoordinator,
        sensor_key: str,
        data: dict[str, Any],
        config_entry_id: str,
    ) -> None:
        """Initialize the sensor."""
        sensor_type = data.get("type", "")
        description = data.get("description", "")

        # Build a display name with type suffix
        if sensor_type == "temperature":
            suffix = "Temperature"
            self._attr_device_class = SensorDeviceClass.TEMPERATURE
            self._attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
            self._attr_icon = "mdi:home-thermometer"
        elif sensor_type == "humidity":
            suffix = "Humidity"
            self._attr_device_class = SensorDeviceClass.HUMIDITY
            self._attr_native_unit_of_measurement = PERCENTAGE
            self._attr_icon = "mdi:water-percent"
        elif sensor_type == "power_prod":
            suffix = "Power Production"
            self._attr_device_class = SensorDeviceClass.POWER
            self._attr_native_unit_of_measurement = UnitOfPower.WATT
            self._attr_icon = "mdi:solar-power"
        elif sensor_type == "power_cons":
            suffix = "Power Consumption"
            self._attr_device_class = SensorDeviceClass.POWER
            self._attr_native_unit_of_measurement = UnitOfPower.WATT
            self._attr_icon = "mdi:power-plug"
        else:
            suffix = ""

        self._attr_name = suffix if suffix else None
        self._sensor_key = sensor_key

        super().__init__(
            coordinator,
            data.get("id", sensor_key),
            f"{description} {suffix}".strip(),
            config_entry_id,
        )
        # Override unique_id to use sensor_key for uniqueness
        self._attr_unique_id = f"{config_entry_id}-{sensor_key}"

    @property
    def native_value(self) -> float | str | None:
        """Return the sensor value."""
        data = self.coordinator.sensors.get(self._sensor_key)
        if data is None:
            return None
        value = data.get("value")
        if value is not None:
            try:
                return float(value)
            except (ValueError, TypeError):
                return value
        return None
