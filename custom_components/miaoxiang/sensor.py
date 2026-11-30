"""Expose only cloud inventory fields, not inferred physical states."""
from homeassistant.components.sensor import SensorEntity
from homeassistant.helpers.entity import DeviceInfo, EntityCategory
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .const import DOMAIN
from .entity import MiaoxiangEntity
from .fountain import PRODUCT_ID, FRESH_WATER, HEATING, FAULT, numeric
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import PERCENTAGE, UnitOfTemperature

SENSORS = (
    ("battery", "電量", SensorDeviceClass.BATTERY, PERCENTAGE, 0, 100, None),
    ("temperature", "水溫", SensorDeviceClass.TEMPERATURE, UnitOfTemperature.CELSIUS, 0, 254, None),
    ("clean_water_tank_state2", "淨水桶狀態", SensorDeviceClass.ENUM, None, None, None, FRESH_WATER),
    ("warm_state", "加熱模式", SensorDeviceClass.ENUM, None, None, None, HEATING),
    ("num_huanshui", "換水次數", None, None, 0, 65535, None),
    ("errorCode2", "設備狀態", SensorDeviceClass.ENUM, None, None, None, FAULT),
)

async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data
    known = set()
    def add_new_devices():
        new_entities = []
        for device in coordinator.data or []:
            key = str(device["deviceId"])
            if key not in known:
                known.add(key)
                new_entities.append(MiaoxiangInventorySensor(coordinator, key))
                if device.get("productId") == PRODUCT_ID:
                    new_entities.extend(MiaoxiangFountainSensor(coordinator, key, spec) for spec in SENSORS)
        if new_entities:
            async_add_entities(new_entities)
    add_new_devices()
    entry.async_on_unload(coordinator.async_add_listener(add_new_devices))

class MiaoxiangInventorySensor(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True
    _attr_name = "Cloud device name"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:cat"

    def __init__(self, coordinator, device_id):
        super().__init__(coordinator)
        self.device_id = device_id
        self._attr_unique_id = f"{device_id}_cloud_name"

    @property
    def device(self):
        return next((item for item in self.coordinator.data or [] if str(item["deviceId"]) == self.device_id), None)

    @property
    def available(self):
        return super().available and self.device is not None

    @property
    def native_value(self):
        return (self.device or {}).get("deviceName")

    @property
    def extra_state_attributes(self):
        device = self.device or {}
        return {key: device[key] for key in ("productId", "familyId") if key in device}

    @property
    def device_info(self):
        device = self.device or {}
        return DeviceInfo(identifiers={(DOMAIN, self.device_id)}, name=device.get("deviceName") or self.device_id, manufacturer="Miaoxiang / Uascent", model=str(device.get("productId", "Unknown")))


class MiaoxiangFountainSensor(MiaoxiangEntity, SensorEntity):
    def __init__(self, coordinator, device_id, spec):
        key, name, device_class, unit, minimum, maximum, options = spec
        super().__init__(coordinator, device_id, key)
        self.property_key = key
        self._attr_name = name
        self._attr_device_class = device_class
        self._attr_native_unit_of_measurement = unit
        self.minimum, self.maximum, self.option_map = minimum, maximum, options
        if options is not None:
            self._attr_options = list(options.values())
        elif key in ("battery", "temperature"):
            self._attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def native_value(self):
        value = numeric(self.raw_value, self.minimum, self.maximum)
        return self.option_map.get(value) if self.option_map is not None else value
