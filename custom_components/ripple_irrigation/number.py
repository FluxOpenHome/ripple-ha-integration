"""Ripple numbers (run durations, thresholds, sleep duration, ...)."""
from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import RippleEntity, async_setup_ripple_entities


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    async_setup_ripple_entities(hass, entry, async_add_entities, "number", RippleNumber)


class RippleNumber(RippleEntity, NumberEntity):
    def _num(self, key: str, default: float) -> float:
        try:
            return float(self._srv_attrs.get(key))
        except (TypeError, ValueError):
            return default

    # The server sends each number's own range (a hand start runs up to 240 min); without one it is 0..100.
    @property
    def native_min_value(self) -> float:
        return self._num("min", 0.0)

    @property
    def native_max_value(self) -> float:
        return self._num("max", 100.0)

    @property
    def native_step(self) -> float:
        return self._num("step", 1.0) or 1.0

    @property
    def native_unit_of_measurement(self) -> str | None:
        return self._srv_attrs.get("unit_of_measurement")

    @property
    def mode(self) -> NumberMode:
        return NumberMode.BOX if self._srv_attrs.get("mode") == "box" else NumberMode.AUTO

    @property
    def extra_state_attributes(self):
        return self._srv_extra

    @property
    def native_value(self) -> float | None:
        try:
            return float(self._entity.get("state"))
        except (TypeError, ValueError):
            return None

    async def async_set_native_value(self, value: float) -> None:
        await self._ripple_send(value)
