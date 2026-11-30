"""Periodic device inventory updates."""
from datetime import timedelta
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from .api import ApiError, AuthenticationError
from .fountain import PRODUCT_ID, PROPERTIES
import logging

class MiaoxiangCoordinator(DataUpdateCoordinator):
    def __init__(self, hass, entry, client):
        super().__init__(hass, logging.getLogger(__name__), name="Miaoxiang", config_entry=entry, update_interval=timedelta(minutes=5))
        self.client = client

    async def _async_update_data(self):
        try:
            devices = await self.client.devices()
            for device in devices:
                if device.get("productId") == PRODUCT_ID and device.get("onLineState") == 1:
                    values, timestamps = await self.client.fountain_properties(device, PROPERTIES)
                    device["properties"] = values
                    device["property_timestamps"] = timestamps
            return devices
        except AuthenticationError as err:
            raise ConfigEntryAuthFailed("App token expired; import a fresh token") from err
        except ApiError as err:
            raise UpdateFailed(str(err)) from err
