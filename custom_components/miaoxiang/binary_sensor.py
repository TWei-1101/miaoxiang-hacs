"""Verified fountain status flags. These entities never send commands."""
from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from .entity import MiaoxiangEntity
from .fountain import PRODUCT_ID, numeric, boolean

FLAGS = (
    ("dirty_water_tank_state", "污水桶已滿", BinarySensorDeviceClass.PROBLEM, 1),
    ("water_plate_state", "飲水盤已安裝", None, 1),
    ("drinkingWaterTrayStatus", "飲水盤缺水", BinarySensorDeviceClass.PROBLEM, 1),
    ("USB_or_DC_state", "外部電源", BinarySensorDeviceClass.POWER, 1),
    ("state_huanshui", "正在換水", BinarySensorDeviceClass.RUNNING, 1),
    ("UV", "UV 殺菌已啟用", None, 1),
    ("ai_huanshui", "AI 換水已啟用", None, 1),
    ("indicatorSwitch", "指示燈已啟用", None, 1),
    ("waterIntakeDisturb", "進水勿擾已啟用", None, 1),
)


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data
    known = set()

    def add_new():
        entities = []
        for device in coordinator.data or []:
            key = str(device["deviceId"])
            if device.get("productId") != PRODUCT_ID or key in known:
                continue
            known.add(key)
            entities.append(MiaoxiangConnectivity(coordinator, key, "connectivity"))
            entities.extend(MiaoxiangFountainFlag(coordinator, key, spec) for spec in FLAGS)
        if entities:
            async_add_entities(entities)

    add_new()
    entry.async_on_unload(coordinator.async_add_listener(add_new))


class MiaoxiangConnectivity(MiaoxiangEntity, BinarySensorEntity):
    requires_online = False
    _attr_name = "雲端連線"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    @property
    def is_on(self):
        value = numeric((self.device or {}).get("onLineState"))
        return None if value is None else value == 1


class MiaoxiangFountainFlag(MiaoxiangEntity, BinarySensorEntity):
    def __init__(self, coordinator, device_id, spec):
        key, name, device_class, on_value = spec
        super().__init__(coordinator, device_id, key)
        self.property_key = key
        self._attr_name = name
        self._attr_device_class = device_class
        self.on_value = on_value

    @property
    def is_on(self):
        value = boolean(self.raw_value)
        return None if value is None else value == bool(self.on_value)
