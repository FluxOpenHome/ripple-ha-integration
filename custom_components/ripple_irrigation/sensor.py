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


# device classes whose value is a reading at a moment (not a running total)
_MEASURED = {"moisture", "temperature", "humidity", "battery", "signal_strength", "pressure", "atmospheric_pressure",
             "carbon_dioxide", "illuminance", "power", "current", "voltage"}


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
    def state_class(self):
        """Measured readings keep long-term statistics. The server may name the class itself."""
        if self._srv_attrs.get("state_class"):
            return self._srv_attrs["state_class"]
        return "measurement" if self.device_class in _MEASURED else None

    @property
    def extra_state_attributes(self):
        return self._srv_extra
