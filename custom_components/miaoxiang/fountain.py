"""Verified data points for Wi-Fi fountain product 982443e6."""
from __future__ import annotations
import math

PRODUCT_ID = "982443e6"
# Names and values were verified against the live product metadata and panel.
PROPERTIES = (
    "battery", "temperature", "clean_water_tank_state2", "dirty_water_tank_state",
    "water_plate_state", "drinkingWaterTrayStatus", "USB_or_DC_state", "UV",
    "warm_state", "state_huanshui", "ai_huanshui", "indicatorSwitch",
    "waterIntakeDisturb", "num_huanshui", "errorCode2",
)
FRESH_WATER = {0: "normal", 1: "dispensed_twice", 2: "low", 3: "low_soon"}
HEATING = {0: "off", 1: "28_c", 2: "35_c"}
FAULT = {0: "normal", 1: "vertical_timeout", 2: "horizontal_timeout", 3: "heating_error",
         4: "frequent_changes", 5: "temperature_error", 6: "temperature_recovered", 7: "tray_sensor_error"}


def boolean(value):
    """History API encodes booleans as strings; panel uses integer flags."""
    if value is True or value in (1, "1", "true"):
        return True
    if value is False or value in (0, "0", "false"):
        return False
    return None


def numeric(value, minimum=None, maximum=None):
    """Reject absent, invalid, boolean and sentinel readings."""
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (ValueError, TypeError):
        return None
    if not math.isfinite(number) or minimum is not None and number < minimum or maximum is not None and number > maximum:
        return None
    return int(number) if number.is_integer() else number


def firmware(device):
    import json
    try:
        extra = json.loads(device.get("extendInfo") or "{}")
        ota = extra.get("otaInfo", {})
        if isinstance(ota, str):
            ota = json.loads(ota)
        value = ota.get("module", {}).get("version")
        return value if isinstance(value, str) else None
    except (ValueError, TypeError, AttributeError):
        return None
