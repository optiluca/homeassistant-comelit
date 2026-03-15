# Comelit SimpleHome MQTT / Vedo

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://github.com/hacs/integration)

A Home Assistant custom integration for **Comelit SimpleHome** (via MQTT) and **Comelit Vedo** alarm systems.

This integration supports a different version of the Comelit platform than the [official Comelit integration](https://www.home-assistant.io/integrations/comelit/) shipped with Home Assistant. The official integration communicates with the Serial Bridge via HTTP, while this one connects directly to the SimpleHome Hub via MQTT.

## Features

### SimpleHome Hub (MQTT)
- **Lights** (on/off and dimmable)
- **Covers** (with position support)
- **Switches**
- **Climate** (heating/cooling with temperature control)
- **Sensors** (temperature, humidity, power consumption/production)
- **Scenes**

### Vedo Alarm System (HTTP)
- **Alarm Control Panel** (arm away, arm night, disarm)
- **Binary Sensors** (zone motion detection, optional)

## Installation

### HACS (Recommended)
1. Open HACS in Home Assistant
2. Go to **Integrations**
3. Click the three dots menu and select **Custom repositories**
4. Add `https://github.com/optiluca/homeassistant-comelit` with category **Integration**
5. Search for "Comelit SimpleHome MQTT" and install

### Manual
1. Copy the `custom_components/comelit_simplehome_mqtt` folder to your Home Assistant `custom_components/` directory
2. Restart Home Assistant

## Configuration

This integration is configured through the Home Assistant UI:

1. Go to **Settings** > **Devices & Services** > **Add Integration**
2. Search for "Comelit SimpleHome MQTT"
3. Select your device type (Hub or Vedo)
4. Enter connection details

### Hub Configuration
| Field | Description | Default |
|-------|-------------|---------|
| Host | Hub IP address | — |
| Port | MQTT port | 1883 |
| Serial | Hub serial number | — |
| Username | Hub login username | — |
| Password | Hub login password | — |
| MQTT User | MQTT broker username | `hsrv-user` |
| MQTT Password | MQTT broker password | — |
| Client ID | MQTT client identifier | `homeassistant` |
| Scan Interval | Status poll interval (seconds) | 5 |

### Vedo Configuration
| Field | Description | Default |
|-------|-------------|---------|
| Host | Vedo IP address | — |
| Port | HTTP port | 80 |
| Password | Vedo PIN code | — |
| Scan Interval | Poll interval (seconds) | 5 |
| Zone Sensors | Expose zone motion sensors | No |

## Migrating from v1.x

Version 2.0 is a complete rewrite. The domain has changed from `comelit` to `comelit_simplehome_mqtt` to avoid conflicts with the official Comelit integration.

**To migrate:**
1. Remove the old integration configuration from `configuration.yaml`
2. Restart Home Assistant
3. Install v2.0 via HACS
4. Configure via the UI (Settings > Devices & Services > Add Integration)
5. Update any automations referencing old entity IDs

## Compatibility

- **Home Assistant**: 2024.1.0+
- **Comelit SimpleHome Hub**: Communicates via MQTT
- **Comelit Vedo**: Communicates via HTTP

## Credits

Originally developed by [@gicamm](https://github.com/gicamm). Refactored to modern HA standards by [@optiluca](https://github.com/optiluca).

## License

[MIT](LICENSE)
