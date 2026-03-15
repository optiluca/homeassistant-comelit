"""Comelit SimpleHome MQTT / Vedo integration."""

from __future__ import annotations

from homeassistant.const import CONF_HOST, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo

from .const import CONF_DEVICE_TYPE, DEVICE_TYPE_HUB, DEVICE_TYPE_VEDO, DOMAIN, _LOGGER
from .coordinator import ComelitConfigEntry, ComelitHubCoordinator, ComelitVedoCoordinator

HUB_PLATFORMS = [
    Platform.CLIMATE,
    Platform.COVER,
    Platform.LIGHT,
    Platform.SCENE,
    Platform.SENSOR,
    Platform.SWITCH,
]

VEDO_PLATFORMS = [
    Platform.ALARM_CONTROL_PANEL,
    Platform.BINARY_SENSOR,
]


async def async_setup_entry(hass: HomeAssistant, entry: ComelitConfigEntry) -> bool:
    """Set up Comelit SimpleHome MQTT from a config entry."""
    device_type = entry.data.get(CONF_DEVICE_TYPE, DEVICE_TYPE_HUB)

    if device_type == DEVICE_TYPE_HUB:
        coordinator = ComelitHubCoordinator(hass, entry)
        await coordinator.async_setup()
        entry.runtime_data = coordinator
        await coordinator.async_config_entry_first_refresh()
        await hass.config_entries.async_forward_entry_setups(entry, HUB_PLATFORMS)
        _LOGGER.info("Comelit SimpleHome Hub integration started")
    else:
        coordinator = ComelitVedoCoordinator(hass, entry)
        entry.runtime_data = coordinator
        await coordinator.async_config_entry_first_refresh()
        await hass.config_entries.async_forward_entry_setups(entry, VEDO_PLATFORMS)
        _LOGGER.info("Comelit Vedo integration started")

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ComelitConfigEntry) -> bool:
    """Unload a config entry."""
    device_type = entry.data.get(CONF_DEVICE_TYPE, DEVICE_TYPE_HUB)
    platforms = HUB_PLATFORMS if device_type == DEVICE_TYPE_HUB else VEDO_PLATFORMS

    unload_ok = await hass.config_entries.async_unload_platforms(entry, platforms)

    if unload_ok:
        coordinator = entry.runtime_data
        if isinstance(coordinator, ComelitHubCoordinator):
            await coordinator.async_shutdown()

    return unload_ok
