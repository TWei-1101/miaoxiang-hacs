"""Read-only live cloud subscription, with bounded reconnect backoff."""
import asyncio
import json
import time
import uuid

import aiohttp

from .api import ApiError, AuthenticationError
from .fountain import PRODUCT_ID


class FountainPush:
    def __init__(self, client, session, devices, on_report):
        self.client = client
        self.session = session
        self.devices = devices
        self.on_report = on_report
        self.connected = asyncio.Event()

    async def run(self):
        delay = 2
        while True:
            try:
                await self._listen()
            except asyncio.CancelledError:
                raise
            except AuthenticationError:
                # The normal inventory poll handles the config-entry reauth flow.
                delay = 60
            except (ApiError, aiohttp.ClientError, TimeoutError):
                pass
            finally:
                self.connected.clear()
            await asyncio.sleep(delay)
            delay = min(delay * 2, 60)

    async def _listen(self):
        token = await self.client.websocket_token()
        url = "wss://ws-us.marsgate.com:50804/messaging/" + uuid.uuid4().hex
        async with self.session.ws_connect(url, params={":X_Access_Token": token}, heartbeat=20,
                timeout=aiohttp.ClientWSTimeout(ws_close=3), max_msg_size=1024 * 1024) as ws:
            subscriptions = {}

            async def subscribe():
                for device in self.devices() or []:
                    identity = str(device["deviceId"])
                    if device.get("productId") != PRODUCT_ID or identity in subscriptions.values():
                        continue
                    request_id = uuid.uuid4().hex
                    subscriptions[request_id] = identity
                    await ws.send_json({"id": request_id, "type": "sub",
                        "topic": f"/device/{PRODUCT_ID}/{identity}/**",
                        "parameter": {"deviceId": identity, "timestamp": int(time.time() * 1000),
                                      "messageId": request_id}, "headers": {"async": True}})

            await subscribe()
            self.connected.set()
            # Rotate before the 24-hour token expiry; also refresh subscriptions
            # when inventory polling discovers another fountain.
            async with asyncio.timeout(23 * 3600):
                while True:
                    try:
                        message = await asyncio.wait_for(ws.receive(), 30)
                    except TimeoutError:
                        await subscribe()
                        continue
                    if message.type in (aiohttp.WSMsgType.CLOSED, aiohttp.WSMsgType.CLOSE, aiohttp.WSMsgType.ERROR):
                        return
                    if message.type != aiohttp.WSMsgType.TEXT:
                        continue
                    try:
                        result = json.loads(message.data)
                    except ValueError:
                        continue
                    if not isinstance(result, dict):
                        continue
                    payload = result.get("payload")
                    identity = subscriptions.get(result.get("requestId"))
                    if (identity and isinstance(payload, dict) and str(payload.get("deviceId")) == identity
                            and payload.get("messageType") == "REPORT_PROPERTY"
                            and isinstance(payload.get("properties"), dict)):
                        self.on_report(identity, payload)
