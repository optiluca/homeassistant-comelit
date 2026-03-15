"""Support for Comelit SimpleHome scenes."""

from __future__ import annotations

from typing import Any

from homeassistant.components.scene import Scene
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
    """Set up Comelit scenes."""
    coordinator: ComelitHubCoordinator = entry.runtime_data  # type: ignore[assignment]
    added: set[str] = set()

    @callback
    def _check_entities() -> None:
        """Add new scene entities."""
        new_entities = []
        for device_id, data in coordinator.scenes.items():
            if device_id not in added:
                added.add(device_id)
                new_entities.append(
                    ComelitSceneEntity(coordinator, device_id, data, entry.entry_id)
                )
        if new_entities:
            async_add_entities(new_entities)

    _check_entities()
    entry.async_on_unload(coordinator.async_add_listener(_check_entities))


class ComelitSceneEntity(ComelitHubBaseEntity, Scene):
    """Representation of a Comelit scene."""

    _attr_name = None

    def __init__(
        self,
        coordinator: ComelitHubCoordinator,
        device_id: str,
        data: dict[str, Any],
        config_entry_id: str,
    ) -> None:
        """Initialize the scene."""
        super().__init__(coordinator, device_id, data["description"], config_entry_id)

    async def async_activate(self, **kwargs: Any) -> None:
        """Activate the scene."""
        await self.coordinator.async_activate_scene(self._device_id)
