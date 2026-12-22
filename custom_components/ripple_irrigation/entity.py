"""Base entity for Ripple — backed by the coordinator's entity feed."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import RippleApiError
from .const import DOMAIN
from .coordinator import RippleCoordinator
from .entity_map import device_info_for, entity_domain


class RippleEntity(CoordinatorEntity[RippleCoordinator]):
    """One HA entity mirroring one server entity_id."""

    _attr_has_entity_name = False

    def __init__(self, coordinator: RippleCoordinator, entity_id: str) -> None:
        super().__init__(coordinator)
        self._eid = entity_id
        self._attr_unique_id = f"ripple_{entity_id}"

    @property
    def _entity(self) -> dict:
        return self.coordinator.data["entities"].get(self._eid, {})

    @property
    def _device(self) -> dict:
        did = str(self._entity.get("device_id", ""))
        return self.coordinator.data["devices"].get(did, {})

    @property
    def name(self) -> str:
        return (
            self._entity.get("friendly_name")
            or self._entity.get("attributes", {}).get("friendly_name")
            or self._eid
        )

    @property
    def available(self) -> bool:
        return self._eid in self.coordinator.data.get("entities", {})

    @property
    def device_info(self):
        return device_info_for(self._device)

    @property
    def _srv_attrs(self) -> dict:
        return self._entity.get("attributes") or {}

    @property
    def _srv_extra(self) -> dict:
        """What the server sends beside the value (a valve's usual current, a running zone's time left, ...)."""
        hidden = ("friendly_name", "unit_of_measurement", "device_class", "state_class", "options", "min", "max", "step", "mode")
        return {k: v for k, v in self._srv_attrs.items() if k not in hidden and v is not None}

    async def _ripple_send(self, value) -> None:
        """Send a command; a refusal shows in Home Assistant with the server's own words."""
        try:
            await self.coordinator.client.set_entity(self._eid, value)
        except RippleApiError as err:
            raise HomeAssistantError(str(err)) from err
        await self.coordinator.async_request_refresh()


def async_setup_ripple_entities(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
    domain: str,
    factory,
) -> None:
    """Create entities for ``domain`` now, and again whenever the server feed
    grows new ones — so a newly-paired device or a new sensor (e.g. a gateway's
    packets/online sensors) shows up without an HA restart. Removal is handled
    by the coordinator pruning the device/entity registry."""
    coordinator = hass.data[DOMAIN][entry.entry_id]
    known: set[str] = set()

    @callback
    def _discover() -> None:
        fresh = []
        for eid in coordinator.data.get("entities", {}):
            if eid in known or entity_domain(eid) != domain:
                continue
            known.add(eid)
            fresh.append(factory(coordinator, eid))
        if fresh:
            async_add_entities(fresh)

    _discover()
    entry.async_on_unload(coordinator.async_add_listener(_discover))
