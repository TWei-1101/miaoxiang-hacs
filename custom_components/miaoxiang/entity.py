"""Shared fountain entity identity and availability."""
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .const import DOMAIN
from .fountain import firmware, numeric


class MiaoxiangEntity(CoordinatorEntity):
    _attr_has_entity_name = True
    property_key = None
    requires_online = True

    def __init__(self, coordinator, device_id, key):
        super().__init__(coordinator)
        self.device_id = device_id
        self._attr_unique_id = f"{device_id}_{key}"

    @property
    def device(self):
        return next((d for d in self.coordinator.data or [] if str(d["deviceId"]) == self.device_id), None)

    @property
    def raw_value(self):
        return (self.device or {}).get("properties", {}).get(self.property_key)

    @property
    def available(self):
        device = self.device
        if not super().available or device is None:
            return False
        if self.requires_online and numeric(device.get("onLineState")) != 1:
            return False
        return self.property_key is None or self.raw_value is not None

    @property
    def extra_state_attributes(self):
        if self.property_key is None:
            return None
        return {"report_timestamp": (self.device or {}).get("property_timestamps", {}).get(self.property_key)}

    @property
    def device_info(self):
        device = self.device or {}
        return DeviceInfo(identifiers={(DOMAIN, self.device_id)}, name=device.get("deviceName") or self.device_id,
                          manufacturer="Miaoxiang / Uascent", model=str(device.get("productId", "Unknown")),
                          sw_version=firmware(device))
