"""Config flow for Comelit SimpleHome MQTT integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, CONF_SCAN_INTERVAL, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv

from .const import (
    CONF_BINARY_SENSORS,
    CONF_CLIENT,
    CONF_DEVICE_TYPE,
    CONF_MQTT_PASSWORD,
    CONF_MQTT_USER,
    CONF_SERIAL,
    DEFAULT_CLIENT,
    DEFAULT_MQTT_PORT,
    DEFAULT_MQTT_USER,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_VEDO_PORT,
    DEVICE_TYPE_HUB,
    DEVICE_TYPE_LIST,
    DEVICE_TYPE_VEDO,
    DOMAIN,
    _LOGGER,
)

STEP_USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_DEVICE_TYPE, default=DEVICE_TYPE_HUB): vol.In(DEVICE_TYPE_LIST),
    }
)

HUB_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST): cv.string,
        vol.Optional(CONF_PORT, default=DEFAULT_MQTT_PORT): cv.port,
        vol.Required(CONF_SERIAL): cv.string,
        vol.Required(CONF_USERNAME): cv.string,
        vol.Required(CONF_PASSWORD): cv.string,
        vol.Optional(CONF_MQTT_USER, default=DEFAULT_MQTT_USER): cv.string,
        vol.Optional(CONF_MQTT_PASSWORD): cv.string,
        vol.Optional(CONF_CLIENT, default=DEFAULT_CLIENT): cv.string,
        vol.Optional(CONF_SCAN_INTERVAL, default=DEFAULT_SCAN_INTERVAL): cv.positive_int,
    }
)

VEDO_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST): cv.string,
        vol.Optional(CONF_PORT, default=DEFAULT_VEDO_PORT): cv.port,
        vol.Required(CONF_PASSWORD): cv.string,
        vol.Optional(CONF_SCAN_INTERVAL, default=DEFAULT_SCAN_INTERVAL): cv.positive_int,
        vol.Optional(CONF_BINARY_SENSORS, default=False): cv.boolean,
    }
)


async def _validate_hub(hass: HomeAssistant, data: dict[str, Any]) -> None:
    """Validate hub connection by attempting MQTT connect."""
    import paho.mqtt.client as mqtt

    host = data[CONF_HOST]
    port = data.get(CONF_PORT, DEFAULT_MQTT_PORT)
    mqtt_user = data.get(CONF_MQTT_USER, DEFAULT_MQTT_USER)
    mqtt_password = data.get(CONF_MQTT_PASSWORD)

    result: dict[str, Any] = {}

    def on_connect(client: mqtt.Client, userdata: Any, flags: Any, rc: int) -> None:
        result["rc"] = rc
        client.disconnect()

    client = mqtt.Client(client_id="ha_config_flow_test")
    client.on_connect = on_connect
    if mqtt_password:
        client.username_pw_set(mqtt_user, mqtt_password)
    else:
        client.username_pw_set(mqtt_user)

    try:
        await hass.async_add_executor_job(client.connect, host, port, 10)
        # Run loop briefly to get the connect callback
        await hass.async_add_executor_job(client.loop_start)
        import asyncio
        await asyncio.sleep(3)
        await hass.async_add_executor_job(client.loop_stop)
    except Exception as err:
        raise ConnectionError(f"Cannot connect to MQTT broker: {err}") from err

    rc = result.get("rc")
    if rc is None:
        raise ConnectionError("Connection timed out")
    if rc == 5:
        raise PermissionError("Invalid MQTT credentials")
    if rc != 0:
        raise ConnectionError(f"MQTT connection failed with code {rc}")


async def _validate_vedo(hass: HomeAssistant, data: dict[str, Any]) -> None:
    """Validate Vedo connection by attempting HTTP login."""
    import aiohttp

    host = data[CONF_HOST]
    port = data.get(CONF_PORT, DEFAULT_VEDO_PORT)
    password = data[CONF_PASSWORD]

    url = f"http://{host}:{port}/login.cgi"
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(
                url,
                data={"code": password},
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                if resp.status != 200:
                    raise ConnectionError(f"HTTP {resp.status}")
                cookie = resp.headers.get("set-cookie")
                if not cookie:
                    raise PermissionError("Invalid Vedo PIN")
    except aiohttp.ClientError as err:
        raise ConnectionError(f"Cannot connect to Vedo: {err}") from err


class ComelitSimplehomeMqttConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Comelit SimpleHome MQTT."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize the config flow."""
        self._device_type: str = DEVICE_TYPE_HUB

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step: choose device type."""
        if user_input is None:
            return self.async_show_form(step_id="user", data_schema=STEP_USER_SCHEMA)

        self._device_type = user_input[CONF_DEVICE_TYPE]

        if self._device_type == DEVICE_TYPE_HUB:
            return await self.async_step_hub()
        return await self.async_step_vedo()

    async def async_step_hub(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Configure Hub connection."""
        errors: dict[str, str] = {}

        if user_input is not None:
            self._async_abort_entries_match({CONF_HOST: user_input[CONF_HOST]})

            try:
                await _validate_hub(self.hass, user_input)
            except ConnectionError:
                errors["base"] = "cannot_connect"
            except PermissionError:
                errors["base"] = "invalid_auth"
            except Exception:
                _LOGGER.exception("Unexpected exception during hub validation")
                errors["base"] = "unknown"
            else:
                return self.async_create_entry(
                    title=f"Hub ({user_input[CONF_HOST]})",
                    data={**user_input, CONF_DEVICE_TYPE: DEVICE_TYPE_HUB},
                )

        return self.async_show_form(
            step_id="hub", data_schema=HUB_SCHEMA, errors=errors
        )

    async def async_step_vedo(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Configure Vedo connection."""
        errors: dict[str, str] = {}

        if user_input is not None:
            self._async_abort_entries_match({CONF_HOST: user_input[CONF_HOST]})

            try:
                await _validate_vedo(self.hass, user_input)
            except ConnectionError:
                errors["base"] = "cannot_connect"
            except PermissionError:
                errors["base"] = "invalid_auth"
            except Exception:
                _LOGGER.exception("Unexpected exception during Vedo validation")
                errors["base"] = "unknown"
            else:
                return self.async_create_entry(
                    title=f"Vedo ({user_input[CONF_HOST]})",
                    data={**user_input, CONF_DEVICE_TYPE: DEVICE_TYPE_VEDO},
                )

        return self.async_show_form(
            step_id="vedo", data_schema=VEDO_SCHEMA, errors=errors
        )

    async def async_step_reauth(
        self, entry_data: dict[str, Any]
    ) -> ConfigFlowResult:
        """Handle reauth flow."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle reauth confirmation."""
        errors: dict[str, str] = {}
        reauth_entry = self._get_reauth_entry()
        entry_data = reauth_entry.data

        if user_input is not None:
            merged = {**entry_data, **user_input}
            try:
                if entry_data.get(CONF_DEVICE_TYPE) == DEVICE_TYPE_HUB:
                    await _validate_hub(self.hass, merged)
                else:
                    await _validate_vedo(self.hass, merged)
            except ConnectionError:
                errors["base"] = "cannot_connect"
            except PermissionError:
                errors["base"] = "invalid_auth"
            except Exception:
                _LOGGER.exception("Unexpected exception during reauth")
                errors["base"] = "unknown"
            else:
                return self.async_update_reload_and_abort(
                    reauth_entry, data=merged
                )

        schema = vol.Schema(
            {vol.Required(CONF_PASSWORD): cv.string}
        )
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=schema,
            errors=errors,
            description_placeholders={"host": entry_data.get(CONF_HOST, "")},
        )
