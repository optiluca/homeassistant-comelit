"""Constants for the Comelit SimpleHome MQTT integration."""

from __future__ import annotations

import logging

_LOGGER = logging.getLogger(__package__)

DOMAIN = "comelit_simplehome_mqtt"

# Config keys
CONF_MQTT_USER = "mqtt_user"
CONF_MQTT_PASSWORD = "mqtt_password"
CONF_SERIAL = "serial"
CONF_CLIENT = "client"
CONF_BINARY_SENSORS = "binary_sensors"
CONF_DEVICE_TYPE = "device_type"

# Device types
DEVICE_TYPE_HUB = "hub"
DEVICE_TYPE_VEDO = "vedo"
DEVICE_TYPE_LIST = [DEVICE_TYPE_HUB, DEVICE_TYPE_VEDO]

# Defaults
DEFAULT_MQTT_PORT = 1883
DEFAULT_VEDO_PORT = 80
DEFAULT_MQTT_USER = "hsrv-user"
DEFAULT_CLIENT = "homeassistant"
DEFAULT_SCAN_INTERVAL = 5

# Hub MQTT protocol constants
COVER_CLOSING_TIME = 30


class RequestType:
    """MQTT request types for Comelit Hub protocol."""

    STATUS = 0
    LIGHT = 1
    AUTOMATION = 1
    TEMPERATURE = 1
    COVER = 1
    SCENARIO = 1
    ANNOUNCE = 13
    LOGIN = 5
    PARAMETERS = 8


class HubFields:
    """Field names used in Hub MQTT messages."""

    TOKEN = "sessiontoken"
    TEMPERATURE = "temperatura"
    TARGET_TEMPERATURE = "soglia_attiva"
    HUMIDITY = "umidita"
    DESCRIPTION = "descrizione"
    INSTANT_POWER = "instant_power"
    ID = "id"
    PRODUCTION = "prod"
    ELEMENTS = "elements"
    COVER_STATUS = "open_status"
    STATUS = "status"
    DATA = "data"
    PARAMETER_NAME = "param_name"
    PARAMETER_VALUE = "param_value"
    SUB_TYPE = "sub_type"
    WINTER_SEASON = "est_inv"


class HubClasses:
    """Device class identifiers in Hub MQTT protocol."""

    LOGICAL = "GEN#PL"
    AUTOMATION = "DOM#AU"
    LIGHT = "DOM#LT"
    FTV = "DOM#CN"
    POWER_CONSUMPTION = "DOM#CN"
    LOAD = "DOM#LC"
    TEMPERATURE = "DOM#CL"
    COVER = "DOM#BL"
    SCENARIO = "GEN#SC"
    OTHER = "DOM#LD"
