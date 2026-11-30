"""Periodic device inventory updates."""
from datetime import timedelta
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from .api import ApiError, AuthenticationError
from .fountain import PRODUCT_ID, PROPERTIES, numeric
from .control import FountainControl
from .push import FountainPush
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.exceptions import HomeAssistantError
import logging
import time

class MiaoxiangCoordinator(DataUpdateCoordinator):
    def __init__(self, hass, entry, client):
        super().__init__(hass, logging.getLogger(__name__), name="Miaoxiang", config_entry=entry, update_interval=timedelta(minutes=1))
        self.client = client
        self.control = FountainControl(client, async_get_clientsession(hass))
        self.push = FountainPush(client, async_get_clientsession(hass), lambda: self.data, self._async_push_report)

    def _async_push_report(self, identity, report):
        properties = {key: value for key, value in report["properties"].items() if key in PROPERTIES}
        if not properties:
            return
        timestamp = numeric(report.get("timestamp"), minimum=1)
        updated = []
        for device in self.data or []:
            if str(device["deviceId"]) == identity:
                properties = {key: value for key, value in properties.items()
                              if not timestamp or timestamp >= (numeric(device.get("property_timestamps", {}).get(key)) or 0)}
                device = {**device, "onLineState": 1, "properties": {**device.get("properties", {}), **properties},
                          "property_timestamps": {**device.get("property_timestamps", {}),
                                                  **{key: timestamp for key in properties}}}
            updated.append(device)
        # Keep the independent 60-second inventory timer: async_set_updated_data
        # would postpone it on every event and could hide device disconnections.
        self.data = updated
        self.async_update_listeners()

    async def async_control(self, device, properties):
        try:
            report = await self.control.write(device, properties)
        except AuthenticationError as err:
            self.config_entry.async_start_reauth(self.hass)
            raise HomeAssistantError("App token expired; reauthenticate the integration") from err
        except ApiError as err:
            raise HomeAssistantError(str(err)) from err
        # History storage can lag behind the live report. Publish confirmed values
        # immediately instead of replacing them with an older history record.
        timestamp = report.get("timestamp") or int(time.time() * 1000)
        confirmed = {**properties, **{key: value for key, value in report.get("properties", {}).items() if key in PROPERTIES}}
        updated = []
        for current in self.data or []:
            if str(current["deviceId"]) == str(device["deviceId"]):
                current = {**current, "properties": {**current.get("properties", {}), **confirmed},
                           "property_timestamps": {**current.get("property_timestamps", {}),
                                                   **{key: timestamp for key in confirmed}}}
            updated.append(current)
        self.async_set_updated_data(updated)

    async def _async_update_data(self):
        started_at = time.time() * 1000
        try:
            devices = await self.client.devices()
            for device in devices:
                if device.get("productId") == PRODUCT_ID and device.get("onLineState") == 1:
                    values, timestamps = await self.client.latest_properties(device)
                    previous = next((item for item in self.data or [] if item["deviceId"] == device["deviceId"]), {})
                    for key, old_time in previous.get("property_timestamps", {}).items():
                        try:
                            if key in PROPERTIES and (
                                timestamps.get(key) and float(old_time or 0) > float(timestamps[key])
                                or not timestamps.get(key) and float(old_time or 0) >= started_at
                            ):
                                values[key] = previous["properties"][key]
                                timestamps[key] = old_time
                        except (ValueError, TypeError):
                            pass
                    device["properties"] = values
                    device["property_timestamps"] = timestamps
            return devices
        except AuthenticationError as err:
            raise ConfigEntryAuthFailed("App token expired; import a fresh token") from err
        except ApiError as err:
            raise UpdateFailed(str(err)) from err
