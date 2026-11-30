"""App-compatible WebSocket commands with device-report confirmation."""
from __future__ import annotations

import asyncio
import json
import time
import uuid

import aiohttp

from .api import ApiError, AuthenticationError
from .fountain import PRODUCT_ID, boolean, numeric

SWITCH_KEYS = ("indicatorSwitch", "UV", "ai_huanshui", "waterIntakeDisturb")
CONTROL_VALUES = {**{key: (0, 1) for key in SWITCH_KEYS}, "warm_state": (0, 1, 2), "now_huanshui": (0, 1)}


def validate_command(device, properties):
    if device.get("productId") != PRODUCT_ID or numeric(device.get("onLineState")) != 1:
        raise ApiError("Fountain is offline or unsupported")
    if len(properties) != 1 or any(key not in CONTROL_VALUES or type(value) is not int or value not in CONTROL_VALUES[key]
                                   for key, value in properties.items()):
        raise ApiError("Unsupported fountain command")


def report_matches(payload, device_id, properties):
    if str(payload.get("deviceId")) != str(device_id) or payload.get("messageType") != "REPORT_PROPERTY":
        return False
    reported = payload.get("properties")
    if not isinstance(reported, dict):
        return False
    if properties == {"now_huanshui": 1}:
        return boolean(reported.get("state_huanshui")) is True
    return all((boolean(reported.get(k)) == bool(v) if k in SWITCH_KEYS or k == "now_huanshui" else numeric(reported.get(k)) == v)
               for k, v in properties.items())


class FountainControl:
    def __init__(self, client, session):
        self.client = client
        self.session = session
        self._lock = asyncio.Lock()

    async def write(self, device, properties):
        validate_command(device, properties)
        if self.client.base_url != "https://api-us.marsgate.com":
            raise ApiError("Controls currently support the verified US data center only")
        async with self._lock:
            no_change = False
            if "now_huanshui" not in properties:
                values, timestamps = await self.client.latest_properties(device)
                no_change = all((boolean(values.get(k)) == bool(v) if k in SWITCH_KEYS else numeric(values.get(k)) == v)
                                for k, v in properties.items())
            token = await self.client.websocket_token()
            message_id = None
            identity = str(device["deviceId"])
            product = device["productId"]
            request_id, subscription_id = uuid.uuid4().hex, uuid.uuid4().hex
            url = "wss://ws-us.marsgate.com:50804/messaging/" + uuid.uuid4().hex
            try:
                async with asyncio.timeout(30):
                    async with self.session.ws_connect(url, params={":X_Access_Token": token}, heartbeat=15,
                                                       timeout=aiohttp.ClientWSTimeout(ws_close=3), max_msg_size=1024 * 1024) as ws:
                        await ws.send_json({"id": subscription_id, "type": "sub",
                            "topic": f"/device/{product}/{identity}/**",
                            "parameter": {"deviceId": identity, "timestamp": int(time.time() * 1000),
                                          "messageId": subscription_id}, "headers": {"async": True}})
                        await ws.send_json({"id": request_id, "type": "sub",
                            "topic": f"/device-message-sender/{product}/{identity}",
                            "parameter": {"productId": product, "deviceId": identity,
                                          "properties": properties, "headers": {"async": True},
                                          "messageType": "WRITE_PROPERTY"}})
                        async for message in ws:
                            if message.type != aiohttp.WSMsgType.TEXT:
                                continue
                            try:
                                result = json.loads(message.data)
                            except ValueError:
                                continue
                            if not isinstance(result, dict):
                                continue
                            payload = result.get("payload", {})
                            if not isinstance(payload, dict):
                                continue
                            if result.get("requestId") == request_id and (result.get("type") == "error" or payload.get("success") is False):
                                raise ApiError("Device rejected the command")
                            if result.get("requestId") == request_id and payload.get("messageId"):
                                message_id = payload.get("messageId")
                            if (no_change and message_id and result.get("requestId") == subscription_id
                                    and payload.get("messageId") == message_id
                                    and payload.get("messageType") == "WRITE_PROPERTY_REPLY"
                                    and str(payload.get("deviceId")) == identity and payload.get("success") is True):
                                return payload
                            if result.get("requestId") == subscription_id and report_matches(payload, identity, properties):
                                return payload
                        raise ApiError("Control connection closed before device confirmation")
            except aiohttp.WSServerHandshakeError as err:
                if err.status in (401, 403):
                    raise AuthenticationError("WebSocket authentication rejected") from None
                raise ApiError("Unable to open control connection") from None
            except (aiohttp.ClientError, TimeoutError):
                # Do not retry a write: it may already have reached the device.
                raise ApiError("Device did not confirm the command; check its state before retrying") from None
