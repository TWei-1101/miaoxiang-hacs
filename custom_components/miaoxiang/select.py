"""Fountain heating mode control."""
from homeassistant.components.select import SelectEntity
from .entity import MiaoxiangEntity
from .fountain import PRODUCT_ID, HEATING, numeric


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data
    known = set()

    def add_new():
        entities = []
        for device in coordinator.data or []:
            identity = str(device["deviceId"])
            if entry.data["region"] != "us" or device.get("productId") != PRODUCT_ID or identity in known:
                continue
            known.add(identity)
            entities.append(FountainHeating(coordinator, identity, "heating_control"))
        async_add_entities(entities)

    add_new()
    entry.async_on_unload(coordinator.async_add_listener(add_new))


class FountainHeating(MiaoxiangEntity, SelectEntity):
    property_key = "warm_state"
    _attr_name = "加熱模式"
    _attr_options = list(HEATING.values())

    @property
    def current_option(self):
        return HEATING.get(numeric(self.raw_value))

    async def async_select_option(self, option):
        value = next(key for key, name in HEATING.items() if name == option)
        await self.coordinator.async_control(self.device, {self.property_key: value})
