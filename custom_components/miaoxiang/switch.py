"""Fountain settings confirmed by device reports."""
from homeassistant.components.switch import SwitchEntity
from .entity import MiaoxiangEntity
from .fountain import PRODUCT_ID, boolean

SWITCHES = (("indicatorSwitch", "指示燈"), ("UV", "UV 殺菌"),
            ("ai_huanshui", "AI 換水"), ("waterIntakeDisturb", "進水勿擾"))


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
            entities.extend(FountainSwitch(coordinator, identity, key, name) for key, name in SWITCHES)
        async_add_entities(entities)

    add_new()
    entry.async_on_unload(coordinator.async_add_listener(add_new))


class FountainSwitch(MiaoxiangEntity, SwitchEntity):
    def __init__(self, coordinator, identity, key, name):
        super().__init__(coordinator, identity, key + "_control")
        self.property_key = key
        self._attr_name = name

    @property
    def is_on(self):
        return boolean(self.raw_value)

    async def async_turn_on(self, **kwargs):
        await self.coordinator.async_control(self.device, {self.property_key: 1})

    async def async_turn_off(self, **kwargs):
        await self.coordinator.async_control(self.device, {self.property_key: 0})
