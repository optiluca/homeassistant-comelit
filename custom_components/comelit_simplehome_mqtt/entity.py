"""Base entities for Comelit SimpleHome MQTT integration."""

from __future__ import annotations

from typing import Any

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import ComelitHubCoordinator, ComelitVedoCoordinator


class ComelitHubBaseEntity(CoordinatorEntity[ComelitHubCoordinator]):
    """Base entity for Comelit Hub devices."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: ComelitHubCoordinator,
        device_id: str,
        description: str,
        config_entry_id: str,
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self._device_id = device_id
        self._attr_unique_id = f"{config_entry_id}-{device_id}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{config_entry_id}-{device_id}")},
            name=description,
            manufacturer="Comelit",
            model="SimpleHome",
            via_device=(DOMAIN, config_entry_id),
        )


class ComelitVedoBaseEntity(CoordinatorEntity[ComelitVedoCoordinator]):
    """Base entity for Comelit Vedo devices."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: ComelitVedoCoordinator,
        area_id: int,
        name: str,
        config_entry_id: str,
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self._area_id = area_id
        self._attr_unique_id = f"{config_entry_id}-vedo-{area_id}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{config_entry_id}-vedo-{area_id}")},
            name=name,
            manufacturer="Comelit",
            model="Vedo",
            via_device=(DOMAIN, config_entry_id),
        )
