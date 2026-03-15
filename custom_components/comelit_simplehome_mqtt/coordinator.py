"""DataUpdateCoordinators for Comelit SimpleHome MQTT integration."""

from __future__ import annotations

import asyncio
import json
from datetime import timedelta
from typing import Any

import paho.mqtt.client as mqtt

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    CONF_HOST,
    CONF_PASSWORD,
    CONF_PORT,
    CONF_SCAN_INTERVAL,
    CONF_USERNAME,
    STATE_CLOSED,
    STATE_CLOSING,
    STATE_OFF,
    STATE_ON,
    STATE_OPEN,
    STATE_OPENING,
    STATE_UNKNOWN,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    CONF_CLIENT,
    CONF_MQTT_PASSWORD,
    CONF_MQTT_USER,
    CONF_SERIAL,
    DEFAULT_CLIENT,
    DEFAULT_MQTT_PORT,
    DEFAULT_MQTT_USER,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    HubClasses,
    HubFields,
    RequestType,
    _LOGGER,
)

type ComelitConfigEntry = ConfigEntry[ComelitHubCoordinator | ComelitVedoCoordinator]


class ComelitHubCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Coordinator for Comelit SimpleHome Hub over MQTT."""

    config_entry: ComelitConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ComelitConfigEntry) -> None:
        """Initialize the Hub coordinator."""
        self._host = entry.data[CONF_HOST]
        self._port = entry.data.get(CONF_PORT, DEFAULT_MQTT_PORT)
        self._mqtt_user = entry.data.get(CONF_MQTT_USER, DEFAULT_MQTT_USER)
        self._mqtt_password = entry.data.get(CONF_MQTT_PASSWORD)
        self._hub_user = entry.data[CONF_USERNAME]
        self._hub_password = entry.data[CONF_PASSWORD]
        self._hub_serial = entry.data[CONF_SERIAL]
        self._client_name = entry.data.get(CONF_CLIENT, DEFAULT_CLIENT)
        scan_interval = entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)

        super().__init__(
            hass=hass,
            logger=_LOGGER,
            config_entry=entry,
            name=f"{DOMAIN}-hub-{self._host}",
            update_interval=timedelta(seconds=scan_interval),
        )

        self._client: mqtt.Client | None = None
        self._sequence_id: int = 1
        self._agent_id: int = 10
        self._sessiontoken: str = ""
        self._connected = asyncio.Event()
        self._status_received = asyncio.Event()

        self.topic_rx = f"HSrv/{self._hub_serial}/rx/{self._client_name}"
        self.topic_tx = f"HSrv/{self._hub_serial}/tx/{self._client_name}"

        # Device data stores
        self.lights: dict[str, dict[str, Any]] = {}
        self.covers: dict[str, dict[str, Any]] = {}
        self.switches: dict[str, dict[str, Any]] = {}
        self.climates: dict[str, dict[str, Any]] = {}
        self.sensors: dict[str, dict[str, Any]] = {}
        self.scenes: dict[str, dict[str, Any]] = {}

        # Entity add callbacks
        self._new_entity_callbacks: dict[str, Any] = {}

    def register_new_entity_callback(
        self, platform: str, callback: Any
    ) -> None:
        """Register a callback for when new entities are discovered."""
        self._new_entity_callbacks[platform] = callback

    async def async_setup(self) -> None:
        """Set up the MQTT connection."""
        self._client = mqtt.Client(client_id=self._client_name)
        self._client.on_message = self._on_message
        self._client.on_connect = self._on_connect
        self._client.on_disconnect = self._on_disconnect

        if self._mqtt_password:
            self._client.username_pw_set(self._mqtt_user, self._mqtt_password)
        else:
            self._client.username_pw_set(self._mqtt_user)

        try:
            await self.hass.async_add_executor_job(
                self._client.connect, self._host, self._port, 45
            )
            await self.hass.async_add_executor_job(self._client.loop_start)
        except Exception as err:
            raise UpdateFailed(f"Failed to connect to MQTT broker: {err}") from err

        # Wait for connection
        try:
            await asyncio.wait_for(self._connected.wait(), timeout=15)
        except asyncio.TimeoutError as err:
            raise UpdateFailed("Timeout waiting for MQTT connection") from err

    async def async_shutdown(self) -> None:
        """Shut down the MQTT connection."""
        if self._client:
            await self.hass.async_add_executor_job(self._client.loop_stop)
            await self.hass.async_add_executor_job(self._client.disconnect)
            self._client = None

    def _on_connect(
        self, client: mqtt.Client, userdata: Any, flags: Any, rc: int
    ) -> None:
        """Handle MQTT connection."""
        if rc == 0:
            client.subscribe(self.topic_tx)
            self._announce()
            self.hass.loop.call_soon_threadsafe(self._connected.set)
            _LOGGER.info("Connected to Comelit Hub at %s", self._host)
        else:
            _LOGGER.error("MQTT connection failed with code %s", rc)

    def _on_disconnect(
        self, client: mqtt.Client, userdata: Any, rc: int
    ) -> None:
        """Handle MQTT disconnection."""
        _LOGGER.warning("Disconnected from Comelit Hub (rc=%s)", rc)
        self.hass.loop.call_soon_threadsafe(self._connected.clear)

    def _on_message(
        self, client: mqtt.Client, userdata: Any, message: mqtt.MQTTMessage
    ) -> None:
        """Handle incoming MQTT messages."""
        try:
            payload = json.loads(message.payload.decode("utf-8"))
            self._dispatch(payload)
        except Exception:
            _LOGGER.exception("Error processing MQTT message")

    def _publish(self, data: dict[str, Any]) -> None:
        """Publish a message to the Hub."""
        if not self._client:
            return
        data["seq_id"] = self._sequence_id
        data["agent_id"] = self._agent_id
        data["sessiontoken"] = self._sessiontoken
        self._client.publish(self.topic_rx, json.dumps(data))
        self._sequence_id += 1

    def _announce(self) -> None:
        """Send announce message."""
        self._publish({
            "req_type": RequestType.ANNOUNCE,
            "req_sub_type": -1,
            "agent_type": 0,
        })

    def _dispatch(self, payload: dict[str, Any]) -> None:
        """Dispatch incoming message by type."""
        try:
            req_type = payload.get("req_type")
            if req_type == RequestType.ANNOUNCE:
                self._handle_announce(payload)
            elif req_type == RequestType.LOGIN:
                self._handle_login(payload)
            elif req_type == RequestType.STATUS:
                self._handle_status(payload)
            elif req_type == RequestType.PARAMETERS:
                self._handle_parameters(payload)
        except Exception:
            _LOGGER.exception("Error dispatching message: %s", payload)

    def _handle_announce(self, payload: dict[str, Any]) -> None:
        """Handle announce response."""
        self._agent_id = payload["out_data"][0]["agent_id"]
        _LOGGER.debug("Announce received. Agent ID: %s", self._agent_id)
        self._publish({
            "req_type": RequestType.LOGIN,
            "req_sub_type": -1,
            "agent_type": 0,
            "user_name": self._hub_user,
            "password": self._hub_password,
        })

    def _handle_login(self, payload: dict[str, Any]) -> None:
        """Handle login response."""
        self._sessiontoken = payload.get(HubFields.TOKEN, "")
        _LOGGER.debug("Login successful, token received")

    def _handle_status(self, payload: dict[str, Any]) -> None:
        """Handle status update."""
        try:
            elements = payload["out_data"][0][HubFields.ELEMENTS]
            self._update_entities(elements)
            self.hass.loop.call_soon_threadsafe(self._status_received.set)
        except Exception:
            _LOGGER.exception("Error handling status update")

    def _handle_parameters(self, payload: dict[str, Any]) -> None:
        """Handle parameters response."""
        _LOGGER.debug("Parameters received: %s", payload.get("params_data"))

    def _update_entities(self, elements: list[dict[str, Any]]) -> None:
        """Recursively process status elements."""
        for item in elements:
            try:
                entity_id = item.get(HubFields.ID, "")

                # Handle logical groups
                if HubClasses.LOGICAL in entity_id:
                    logical_elements = item.get(HubFields.DATA, {}).get(
                        HubFields.ELEMENTS, []
                    )
                    for logical_element in logical_elements:
                        logical_data = logical_element.get(HubFields.DATA, {})
                        if HubClasses.LOGICAL in logical_data.get(HubFields.ID, ""):
                            self._update_entities(
                                logical_data.get(HubFields.ELEMENTS, [])
                            )
                        else:
                            self._update_entities([logical_data])

                # Extract data dict if nested
                data = item.get(HubFields.DATA, item)

                description = data.get(HubFields.DESCRIPTION, "")

                if HubClasses.POWER_CONSUMPTION in entity_id or HubClasses.FTV in entity_id:
                    self._update_sensor(entity_id, description, data)
                elif HubClasses.TEMPERATURE in entity_id:
                    self._update_sensor(entity_id, description, data)
                    if HubFields.SUB_TYPE in data and data.get("sub_type") in (12, 16):
                        self._update_climate(entity_id, description, data)
                elif HubClasses.LIGHT in entity_id:
                    self._update_light(entity_id, description, data)
                elif HubClasses.COVER in entity_id:
                    self._update_cover(
                        entity_id, description, data, HubFields.COVER_STATUS
                    )
                elif HubClasses.AUTOMATION in entity_id:
                    self._update_cover(
                        entity_id, description, data, HubFields.STATUS
                    )
                elif HubClasses.SCENARIO in entity_id:
                    self._update_scene(entity_id, description, data)
                elif HubClasses.OTHER in entity_id:
                    self._update_switch(entity_id, description, data)
            except Exception:
                _LOGGER.exception("Error updating entity: %s", item)

    def _update_light(
        self, entity_id: str, description: str, data: dict[str, Any]
    ) -> None:
        """Update or add a light entity."""
        is_dimmable = data.get("type") == 3 and data.get("sub_type") == 4
        brightness = int(data.get("bright", 0)) if is_dimmable else None
        state = STATE_ON if data.get(HubFields.STATUS) == "1" else STATE_OFF

        is_new = entity_id not in self.lights
        self.lights[entity_id] = {
            "id": entity_id,
            "description": description,
            "state": state,
            "brightness": brightness,
            "is_dimmable": is_dimmable,
        }
        if is_new:
            self._notify_new_entity("light", entity_id)

    def _update_cover(
        self,
        entity_id: str,
        description: str,
        data: dict[str, Any],
        status_key: str,
    ) -> None:
        """Update or add a cover entity."""
        if "position" in data:
            status = data.get(HubFields.STATUS, "0")
            if status == "0":
                state = STATE_OPEN if data.get(status_key) == "1" else STATE_CLOSED
            elif status == "1":
                state = STATE_OPENING
            elif status == "2":
                state = STATE_CLOSING
            else:
                state = STATE_UNKNOWN
            position = int(100 * float(data["position"]) / 255)
        else:
            state = STATE_UNKNOWN
            position = -1

        is_new = entity_id not in self.covers
        self.covers[entity_id] = {
            "id": entity_id,
            "description": description,
            "state": state,
            "position": position,
        }
        if is_new:
            self._notify_new_entity("cover", entity_id)

    def _update_switch(
        self, entity_id: str, description: str, data: dict[str, Any]
    ) -> None:
        """Update or add a switch entity."""
        state = STATE_ON if data.get(HubFields.STATUS) == "1" else STATE_OFF
        is_new = entity_id not in self.switches
        self.switches[entity_id] = {
            "id": entity_id,
            "description": description,
            "state": state,
        }
        if is_new:
            self._notify_new_entity("switch", entity_id)

    def _update_sensor(
        self, entity_id: str, description: str, data: dict[str, Any]
    ) -> None:
        """Update or add a sensor entity."""
        if HubClasses.POWER_CONSUMPTION in entity_id or HubClasses.FTV in entity_id:
            value = format(float(data.get(HubFields.INSTANT_POWER, 0)), ".2f")
            prod = data.get(HubFields.PRODUCTION) == "1"
            sensor_type = "power_prod" if prod else "power_cons"
            sensor_key = f"{entity_id}_{sensor_type}"
            is_new = sensor_key not in self.sensors
            self.sensors[sensor_key] = {
                "id": entity_id,
                "key": sensor_key,
                "description": description,
                "value": value,
                "type": sensor_type,
                "prod": prod,
            }
        else:
            value = format(float(data.get(HubFields.TEMPERATURE, 0)), ".1f")
            value = float(value) / 10
            sensor_key = f"{entity_id}_temperature"
            is_new = sensor_key not in self.sensors
            self.sensors[sensor_key] = {
                "id": entity_id,
                "key": sensor_key,
                "description": description,
                "value": value,
                "type": "temperature",
            }

            # Add humidity sensor if available
            if data.get("type") == 9 and data.get("sub_type") == 16:
                humidity = data.get(HubFields.HUMIDITY)
                if humidity is not None:
                    hum_key = f"{entity_id}_humidity"
                    hum_is_new = hum_key not in self.sensors
                    self.sensors[hum_key] = {
                        "id": entity_id,
                        "key": hum_key,
                        "description": description,
                        "value": float(humidity),
                        "type": "humidity",
                    }
                    if hum_is_new:
                        self._notify_new_entity("sensor", hum_key)

        if is_new:
            self._notify_new_entity("sensor", sensor_key)

    def _update_climate(
        self, entity_id: str, description: str, data: dict[str, Any]
    ) -> None:
        """Update or add a climate entity."""
        measured_temp = float(format(float(data.get(HubFields.TEMPERATURE, 0)), ".1f")) / 10
        target_temp = float(format(float(data.get(HubFields.TARGET_TEMPERATURE, 0)), ".1f")) / 10
        is_enabled = int(data.get("auto_man", 0)) == 2
        is_winter = bool(int(data.get(HubFields.WINTER_SEASON, 0)))
        status = bool(int(data.get(HubFields.STATUS, 0)))

        state_dict: dict[str, Any] = {
            "is_enabled": is_enabled,
            "is_winter_season": is_winter,
            "status": status,
            "measured_temperature": measured_temp,
            "target_temperature": target_temp,
        }
        if HubFields.HUMIDITY in data:
            state_dict["measured_humidity"] = float(data[HubFields.HUMIDITY])

        is_new = entity_id not in self.climates
        self.climates[entity_id] = {
            "id": entity_id,
            "description": description,
            **state_dict,
        }
        if is_new:
            self._notify_new_entity("climate", entity_id)

    def _update_scene(
        self, entity_id: str, description: str, data: dict[str, Any]
    ) -> None:
        """Update or add a scene entity."""
        is_new = entity_id not in self.scenes
        self.scenes[entity_id] = {
            "id": entity_id,
            "description": description,
        }
        if is_new:
            self._notify_new_entity("scene", entity_id)

    def _notify_new_entity(self, platform: str, entity_id: str) -> None:
        """Notify that a new entity was discovered."""
        callback = self._new_entity_callbacks.get(platform)
        if callback:
            self.hass.loop.call_soon_threadsafe(
                self.hass.async_create_task, callback(entity_id)
            )

    async def _async_update_data(self) -> dict[str, Any]:
        """Request status update from the Hub."""
        if not self._sessiontoken:
            _LOGGER.debug("No session token yet, skipping status request")
            return self._get_data()

        self._status_received.clear()

        await self.hass.async_add_executor_job(
            self._publish,
            {
                "req_type": RequestType.STATUS,
                "req_sub_type": -1,
                "obj_id": "GEN#17#13#1",
                "detail_level": 1,
            },
        )

        try:
            await asyncio.wait_for(self._status_received.wait(), timeout=10)
        except asyncio.TimeoutError:
            _LOGGER.warning("Timeout waiting for status response from Hub")

        return self._get_data()

    def _get_data(self) -> dict[str, Any]:
        """Return current data snapshot."""
        return {
            "lights": self.lights,
            "covers": self.covers,
            "switches": self.switches,
            "climates": self.climates,
            "sensors": self.sensors,
            "scenes": self.scenes,
        }

    # Command methods
    async def async_light_on(self, device_id: str, brightness: int | None = None) -> None:
        """Turn on a light."""
        if brightness is None:
            act_params = [1]
            act_type = 0
        else:
            act_params = [brightness, -1]
            act_type = 11

        await self.hass.async_add_executor_job(
            self._publish,
            {
                "req_type": RequestType.LIGHT,
                "req_sub_type": 3,
                "obj_id": device_id,
                "act_type": act_type,
                "act_params": act_params,
            },
        )

    async def async_light_off(self, device_id: str) -> None:
        """Turn off a light."""
        await self.hass.async_add_executor_job(
            self._publish,
            {
                "req_type": RequestType.LIGHT,
                "req_sub_type": 3,
                "obj_id": device_id,
                "act_type": 0,
                "act_params": [0],
            },
        )

    async def async_switch_on(self, device_id: str) -> None:
        """Turn on a switch."""
        await self.hass.async_add_executor_job(
            self._publish,
            {
                "req_type": RequestType.AUTOMATION,
                "req_sub_type": 3,
                "obj_id": device_id,
                "act_type": 0,
                "act_params": [1],
            },
        )

    async def async_switch_off(self, device_id: str) -> None:
        """Turn off a switch."""
        await self.hass.async_add_executor_job(
            self._publish,
            {
                "req_type": RequestType.AUTOMATION,
                "req_sub_type": 3,
                "obj_id": device_id,
                "act_type": 0,
                "act_params": [0],
            },
        )

    async def async_cover_up(self, device_id: str) -> None:
        """Open a cover."""
        await self.hass.async_add_executor_job(
            self._publish,
            {
                "req_type": RequestType.COVER,
                "req_sub_type": 3,
                "obj_id": device_id,
                "act_type": 0,
                "act_params": [1],
            },
        )

    async def async_cover_down(self, device_id: str) -> None:
        """Close a cover."""
        await self.hass.async_add_executor_job(
            self._publish,
            {
                "req_type": RequestType.COVER,
                "req_sub_type": 3,
                "obj_id": device_id,
                "act_type": 0,
                "act_params": [0],
            },
        )

    async def async_cover_position(self, device_id: str, position: int) -> None:
        """Set cover position."""
        await self.hass.async_add_executor_job(
            self._publish,
            {
                "req_type": RequestType.COVER,
                "req_sub_type": 3,
                "obj_id": device_id,
                "act_type": 52,
                "act_params": [int(position * 255 / 100)],
            },
        )

    async def async_climate_set_temperature(
        self, device_id: str, temperature: float
    ) -> None:
        """Set climate target temperature."""
        await self.hass.async_add_executor_job(
            self._publish,
            {
                "req_type": RequestType.TEMPERATURE,
                "req_sub_type": 3,
                "obj_id": device_id,
                "act_type": 2,
                "act_params": [int(temperature * 10)],
            },
        )

    async def async_climate_set_mode(self, device_id: str, mode: str) -> None:
        """Set climate HVAC mode."""
        from homeassistant.components.climate import HVACMode

        if mode == HVACMode.HEAT:
            act_type = 4
            act_params = [1]
        elif mode == HVACMode.COOL:
            act_type = 4
            act_params = [0]
        else:  # OFF
            act_type = 0
            act_params = [0]

        await self.hass.async_add_executor_job(
            self._publish,
            {
                "req_type": RequestType.TEMPERATURE,
                "req_sub_type": 3,
                "obj_id": device_id,
                "act_type": act_type,
                "act_params": act_params,
            },
        )

    async def async_activate_scene(self, device_id: str) -> None:
        """Activate a scene."""
        await self.hass.async_add_executor_job(
            self._publish,
            {
                "req_type": RequestType.SCENARIO,
                "req_sub_type": 3,
                "obj_id": device_id,
                "act_type": 1000,
                "act_params": [],
            },
        )


class ComelitVedoCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Coordinator for Comelit Vedo alarm system over HTTP."""

    config_entry: ComelitConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ComelitConfigEntry) -> None:
        """Initialize the Vedo coordinator."""
        self._host = entry.data[CONF_HOST]
        self._port = entry.data.get(CONF_PORT, 80)
        self._password = entry.data[CONF_PASSWORD]
        self._expose_bin_sensors = entry.data.get("binary_sensors", False)
        scan_interval = entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)

        super().__init__(
            hass=hass,
            logger=_LOGGER,
            config_entry=entry,
            name=f"{DOMAIN}-vedo-{self._host}",
            update_interval=timedelta(seconds=scan_interval),
        )

        self.areas: dict[int, dict[str, Any]] = {}
        self.zones: dict[int, dict[str, Any]] = {}
        self._new_entity_callbacks: dict[str, Any] = {}

    def register_new_entity_callback(
        self, platform: str, callback: Any
    ) -> None:
        """Register a callback for new entities."""
        self._new_entity_callbacks[platform] = callback

    async def _do_login(self) -> str | None:
        """Login to Vedo and return cookie."""
        import aiohttp
        import time

        millis = int(round(time.time() * 1000))
        url = f"http://{self._host}:{self._port}/login.cgi?_={millis}"
        headers = {
            "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
            "User-Agent": "Mozilla/5.0",
            "X-Requested-With": "XMLHttpRequest",
        }

        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    url,
                    data={"code": self._password},
                    headers=headers,
                    timeout=aiohttp.ClientTimeout(total=10),
                ) as resp:
                    if resp.status == 200:
                        cookie = resp.headers.get("set-cookie")
                        if cookie:
                            return cookie
                        _LOGGER.warning("Vedo login: no cookie returned")
                    else:
                        _LOGGER.error("Vedo login failed with status %s", resp.status)
        except Exception:
            _LOGGER.exception("Vedo login error")

        return None

    async def _do_logout(self, uid: str) -> None:
        """Logout from Vedo."""
        import aiohttp
        import time

        millis = int(round(time.time() * 1000))
        url = f"http://{self._host}:{self._port}/login.cgi?_={millis}"
        headers = {
            "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
            "User-Agent": "Mozilla/5.0",
            "X-Requested-With": "XMLHttpRequest",
            "Cookie": uid,
        }

        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    url,
                    data={"logout": "1"},
                    headers=headers,
                    timeout=aiohttp.ClientTimeout(total=10),
                ) as _:
                    pass
        except Exception:
            pass

    async def _do_get(
        self, uid: str, path: str
    ) -> dict[str, Any] | None:
        """GET a JSON resource from Vedo."""
        import aiohttp
        import time

        millis = int(round(time.time() * 1000))
        separator = "&" if "?" in path else "?"
        url = f"http://{self._host}:{self._port}/{path}{separator}_={millis}"
        headers = {
            "User-Agent": "Mozilla/5.0",
            "X-Requested-With": "XMLHttpRequest",
            "Accept": "*/*",
            "Cookie": uid,
        }

        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    url,
                    headers=headers,
                    timeout=aiohttp.ClientTimeout(total=10),
                ) as resp:
                    resp.raise_for_status()
                    text = await resp.text(encoding="iso-8859-1")
                    return json.loads(text)
        except Exception:
            _LOGGER.exception("Vedo GET error for %s", path)
            return None

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch data from Vedo."""
        from homeassistant.components.alarm_control_panel import AlarmControlPanelState

        uid = await self._do_login()
        if not uid:
            raise UpdateFailed("Failed to login to Vedo")

        try:
            zone_desc = await self._do_get(uid, "user/zone_desc.json")
            zone_stat = await self._do_get(uid, "user/zone_stat.json")
            area_desc = await self._do_get(uid, "user/area_desc.json")
            area_stat = await self._do_get(uid, "user/area_stat.json")

            if not all([zone_desc, zone_stat, area_desc, area_stat]):
                raise UpdateFailed("Failed to fetch Vedo data")

            # Process zones (binary sensors)
            if self._expose_bin_sensors:
                descriptions = zone_desc["description"]
                zone_statuses = zone_stat["status"].split(",")
                in_area = zone_desc["in_area"]

                for i in range(len(in_area)):
                    if in_area[i] == "Not logged":
                        raise UpdateFailed("Cookie expired")
                    if in_area[i] != 0:
                        zone_status = int(zone_statuses[i], 16)
                        state = STATE_ON if (zone_status & 1) != 0 else STATE_OFF
                        is_new = i not in self.zones
                        self.zones[i] = {
                            "id": i,
                            "name": descriptions[i],
                            "state": state,
                        }
                        if is_new:
                            cb = self._new_entity_callbacks.get("binary_sensor")
                            if cb:
                                self.hass.async_create_task(cb(i))

            # Process areas (alarm panels)
            descs = area_desc["description"]
            armed = area_stat["armed"]
            p1_pres = area_desc.get("p1_pres", [])

            for i in range(len(descs)):
                if armed[i] == 4:
                    state = AlarmControlPanelState.ARMED_AWAY
                elif armed[i] == 1:
                    state = AlarmControlPanelState.ARMED_NIGHT
                else:
                    state = AlarmControlPanelState.DISARMED

                is_new = i not in self.areas
                self.areas[i] = {
                    "id": i,
                    "name": descs[i],
                    "state": state,
                    "armed": armed[i],
                }
                if is_new:
                    cb = self._new_entity_callbacks.get("alarm_control_panel")
                    if cb:
                        self.hass.async_create_task(cb(i))

        finally:
            await self._do_logout(uid)

        return {
            "areas": self.areas,
            "zones": self.zones,
        }

    async def async_arm(self, area_id: int) -> None:
        """Arm an area."""
        await self._arm_disarm("tot", area_id)

    async def async_arm_night(self, area_id: int) -> None:
        """Arm an area in night mode."""
        await self._arm_disarm("p1", area_id)

    async def async_disarm(self, area_id: int) -> None:
        """Disarm an area."""
        await self._arm_disarm("dis", area_id)

    async def _arm_disarm(self, key: str, area_id: int) -> None:
        """Execute arm/disarm command."""
        for attempt in range(1, 6):
            try:
                uid = await self._do_login()
                if not uid:
                    continue
                path = f"action.cgi?vedo=1&{key}={area_id}&force=1"
                await self._do_get(uid, path)
                await self._do_logout(uid)
                _LOGGER.info("Vedo area %s: %s successful", area_id, key)
                return
            except Exception:
                if attempt == 5:
                    _LOGGER.exception(
                        "Failed to %s area %s after 5 attempts", key, area_id
                    )
                else:
                    _LOGGER.warning(
                        "Attempt %s to %s area %s failed, retrying",
                        attempt,
                        key,
                        area_id,
                    )
                await asyncio.sleep(2)
