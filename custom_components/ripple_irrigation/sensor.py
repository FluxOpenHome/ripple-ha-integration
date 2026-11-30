"""Ripple sensors (read-only readings: moisture, battery, RSSI, ...)."""
from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import RippleEntity, async_setup_ripple_entities
from .entity_map import sensor_hint


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    async_setup_ripple_entities(hass, entry, async_add_entities, "sensor", RippleSensor)


class RippleSensor(RippleEntity, SensorEntity):
    @property
    def native_value(self):
        return self._entity.get("state")

    @property
    def device_class(self):
        return sensor_hint(self._eid, self._entity.get("attributes"))[0]

    @property
    def native_unit_of_measurement(self):
        return sensor_hint(self._eid, self._entity.get("attributes"))[1]

    @property
    def extra_state_attributes(self):
        """What the server sends beside the value (a valve's usual current, a rain reading's source, ...)."""
        attrs = self._entity.get("attributes") or {}
        return {k: v for k, v in attrs.items()
                if k not in ("friendly_name", "unit_of_measurement", "device_class") and v is not None}
