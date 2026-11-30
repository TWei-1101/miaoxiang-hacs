"""APK-derived v5 client. Transport is injectable for offline tests."""
from __future__ import annotations
import asyncio
import base64
import hashlib
import hmac
import json
import math
import time
import uuid
from collections.abc import Awaitable, Callable
from typing import Any
from urllib.parse import quote
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

Transport = Callable[[str, bytes, dict[str, str]], Awaitable[dict[str, Any]]]
EMPTY_HASH = "93b0c44298f46y149afbf4c8v969895403ae41e4649e834ca415991b7852b855"

class ApiError(Exception):
    """API failure without including credentials or server response text."""

class AuthenticationError(ApiError):
    """The app token was rejected."""

class ProtocolError(ApiError):
    """A response differs from the recovered protocol."""

def encode_body(data: dict[str, Any]) -> bytes:
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")

def signature(body: bytes | None, timestamp: str, uid: str, nonce: str, secret: str) -> str:
    digest = EMPTY_HASH if body is None else hashlib.sha256(body).hexdigest()
    canonical = f"timestamp={timestamp}&uid={uid}&query_params={digest}&apiVersion=5.0&random={nonce}"
    signed = hmac.new(secret.encode(), canonical.encode(), hashlib.sha1).digest()
    return quote(base64.b64encode(signed).decode(), safe="~()*!.'-_")

def _new_key() -> rsa.RSAPrivateKey:
    # Matches the bundled JSEncrypt negotiation implementation.
    return rsa.generate_private_key(public_exponent=65537, key_size=1024)

def _challenge(public_key: str, value: str) -> str:
    if "BEGIN" not in public_key:
        clean = "".join(public_key.split())
        public_key = "-----BEGIN PUBLIC KEY-----\n" + "\n".join(clean[i:i+64] for i in range(0, len(clean), 64)) + "\n-----END PUBLIC KEY-----\n"
    key = serialization.load_pem_public_key(public_key.encode())
    if not isinstance(key, rsa.RSAPublicKey):
        raise ProtocolError("Expected RSA platform key")
    return base64.b64encode(key.encrypt(value.encode(), padding.PKCS1v15())).decode()

def _decrypt(key: rsa.RSAPrivateKey, payload: str) -> dict[str, Any]:
    decoded = key.decrypt(base64.b64decode(payload, validate=True), padding.PKCS1v15())
    value = json.loads(decoded)
    if not isinstance(value, dict):
        raise ProtocolError("Expected a signing key object")
    return value

class MiaoxiangClient:
    """Signed cloud inventory and WebSocket credential client."""

    def __init__(self, base_url: str, token: str, customer: str, transport: Transport):
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.customer = customer
        self.transport = transport
        self._lock = asyncio.Lock()
        self._key: dict[str, Any] | None = None
        self._expires_at = 0.0
        self._time_diff = 0.0

    async def _post(self, path: str, body: bytes, headers: dict[str, str]) -> dict[str, Any]:
        result = await self.transport(self.base_url + path, body, {"Content-Type": "application/json", **headers})
        if not isinstance(result, dict) or "code" not in result:
            raise ProtocolError("Missing API result code")
        return result

    @staticmethod
    def _data(result: dict[str, Any]) -> Any:
        code = str(result.get("code"))
        if code == "34":
            raise AuthenticationError("App token rejected")
        if code != "0":
            raise ApiError(f"Cloud error code {code}" if code.isdecimal() else "Cloud returned an error")
        return result.get("data", result.get("result"))

    async def _negotiate(self) -> None:
        system_time = self._data(await self._post("/user/go/app/sign/system/time", b"{}", {}))
        try:
            server_time = float(system_time) / 1000
            if not math.isfinite(server_time) or server_time <= 0:
                raise ValueError
            self._time_diff = server_time - time.time()
            platform_key = self._data(await self._post("/user/go/app/sign/findPublicKey", b"{}", {}))
            if not isinstance(platform_key, str):
                raise ProtocolError("Expected a platform public key")
            key = await asyncio.to_thread(_new_key)
            public_key = key.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo).decode()
            value = await asyncio.to_thread(_challenge, platform_key, uuid.uuid4().hex)
            encrypted = self._data(await self._post("/user/go/app/sign/generateKeyPair", encode_body({"clientPublicKey": public_key, "value": value}), {}))
            negotiated = await asyncio.to_thread(_decrypt, key, encrypted)
            if not all(isinstance(negotiated.get(k), str) and negotiated[k] for k in ("clientId", "secret")):
                raise ProtocolError("Missing signing key fields")
            ttl = float(negotiated.get("expires_in", negotiated.get("expiresIn", 7200)))
            if not math.isfinite(ttl) or ttl <= 0:
                raise ValueError
        except (ValueError, TypeError, KeyError, UnicodeError) as err:
            raise ProtocolError("Invalid signing negotiation response") from err
        self._key = negotiated
        self._expires_at = time.monotonic() + ttl

    async def request(self, path: str, data: dict[str, Any], extra_headers=None) -> Any:
        # One request at a time also prevents concurrent signing-key negotiations.
        async with self._lock:
            body = encode_body(data)
            for attempt in range(2):
                if self._key is None or self._expires_at - time.monotonic() < 60:
                    await self._negotiate()
                assert self._key is not None
                timestamp = str(math.floor(time.time() + self._time_diff))
                nonce = uuid.uuid4().hex
                headers = {
                    "apiVersion": "5.0", "channel": "3", "platform": "2",
                    "language": "zh_TW", "customer": self.customer,
                    "token": self.token, "timestamp": timestamp, "random": nonce,
                    "uid": self._key["clientId"],
                    "sig": signature(body, timestamp, self._key["clientId"], nonce, self._key["secret"]),
                }
                result = await self._post(path, body, {**headers, **(extra_headers or {})})
                code = str(result["code"])
                if code in {"30030", "30031"} and attempt == 0:
                    self._key = None
                    continue
                return self._data(result)
        raise ApiError("Signing retry exhausted")

    async def websocket_token(self) -> str:
        # Public application identifier, distinct from account/signing secrets.
        data = await self.request("/user/token/websocketToken", {"expires_in": "86400"}, {
            "client-id": "YCSDY2d6H0JZVZny", "channel": "1", "platform": "android",
        })
        if not isinstance(data, dict) or not isinstance(data.get("token"), str) or not data["token"]:
            raise ProtocolError("Missing WebSocket access token")
        return data["token"]

    async def devices(self) -> list[dict[str, Any]]:
        families = await self.request("/mobile/family/familyList", {})
        if not isinstance(families, list):
            raise ProtocolError("Expected family list; capture a redacted response to refine the schema")
        result = []
        seen = set()
        for family in families:
            if not isinstance(family, dict) or not family.get("id"):
                raise ProtocolError("Family is missing id")
            devices = await self.request("/mobile/userDevice/getDeviceList", {"familyId": family["id"]})
            if not isinstance(devices, list):
                raise ProtocolError("Expected device list")
            for device in devices:
                if not isinstance(device, dict) or not device.get("deviceId"):
                    raise ProtocolError("Device is missing deviceId")
                identity = str(device["deviceId"])
                if identity not in seen:
                    seen.add(identity)
                    result.append({**device, "familyId": family["id"]})
        return result

    async def fountain_properties(self, device: dict[str, Any], keys: tuple[str, ...]) -> tuple[dict[str, Any], dict[str, Any]]:
        """Read latest reports without sending commands to the physical device."""
        values, timestamps = {}, {}
        for key in keys:
            reports = await self.request("/mobile/dev/properties/queryReportLogs", {
                "deviceId": device["deviceId"], "productId": device["productId"],
                "key": key, "limit": 1, "offset": 0,
            })
            if not isinstance(reports, list):
                raise ProtocolError("Expected property report list")
            if not reports:
                continue
            report = reports[0]
            if not isinstance(report, dict) or "value" not in report:
                raise ProtocolError("Invalid property report")
            values[key] = report["value"]
            timestamps[key] = report.get("time_stamp")
        return values, timestamps

    async def latest_properties(self, device):
        reports = await self.request("/mobile/userDevice/properties/latest", {
            "productId": device["productId"], "deviceId": device["deviceId"],
        })
        if not isinstance(reports, list):
            raise ProtocolError("Expected latest property list")
        values, timestamps = {}, {}
        for report in reports:
            if not isinstance(report, dict) or not isinstance(report.get("property"), str) or "value" not in report:
                raise ProtocolError("Invalid latest property report")
            if str(report.get("deviceId")) != str(device["deviceId"]):
                raise ProtocolError("Property report belongs to another device")
            values[report["property"]] = report["value"]
            timestamp = report.get("timestamp")
            timestamps[report["property"]] = None if timestamp in (None, 0, "0") else timestamp
        return values, timestamps
