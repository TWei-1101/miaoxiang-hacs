"""User-triggered water change with fresh tank and tray checks."""
from homeassistant.components.button import ButtonEntity
from homeassistant.exceptions import HomeAssistantError
from .api import ApiError
from .entity import MiaoxiangEntity
from .fountain import PRODUCT_ID, boolean, numeric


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
            entities.append(FountainChangeWater(coordinator, identity, "change_water"))
        async_add_entities(entities)

    add_new()
    entry.async_on_unload(coordinator.async_add_listener(add_new))


class FountainChangeWater(MiaoxiangEntity, ButtonEntity):
    _attr_name = "立即換水"
    _attr_icon = "mdi:water-sync"

    async def async_press(self):
        device = self.device
        if not device:
            raise HomeAssistantError("Fountain is unavailable")
        try:
            values, _ = await self.coordinator.client.latest_properties(device)
        except ApiError as err:
            raise HomeAssistantError(str(err)) from err
        if (boolean(values.get("state_huanshui")) is not False
                or boolean(values.get("dirty_water_tank_state")) is not False
                or boolean(values.get("water_plate_state")) is not True
                or numeric(values.get("clean_water_tank_state2")) not in (0, 1)):
            raise HomeAssistantError("Check the water tanks and tray; fountain must not already be changing water")
        # This is a momentary command, absent from persistent property reports.
        await self.coordinator.async_control(device, {"now_huanshui": 1})
