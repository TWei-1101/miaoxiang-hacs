"""Experimental Miaoxiang fountain integration."""
from homeassistant.const import Platform
from .coordinator import MiaoxiangCoordinator
from .transport import make_client

PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR, Platform.SWITCH, Platform.SELECT, Platform.BUTTON]

async def async_setup_entry(hass, entry):
    coordinator = MiaoxiangCoordinator(hass, entry, make_client(hass, entry.data))
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    if entry.data["region"] == "us":
        entry.async_create_background_task(hass, coordinator.push.run(), "Miaoxiang live reports")
    return True

async def async_unload_entry(hass, entry):
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
