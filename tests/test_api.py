import asyncio
import base64
import hashlib
import hmac
import importlib.util
import json
from pathlib import Path
import time
import unittest
from urllib.parse import quote
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa, padding

spec = importlib.util.spec_from_file_location("api", Path(__file__).resolve().parents[1] / "custom_components/miaoxiang/api.py")
api = importlib.util.module_from_spec(spec)
spec.loader.exec_module(api)

class SigningTests(unittest.TestCase):
    def test_unicode_body_and_hmac_sha1(self):
        body = api.encode_body({"name": "喵", "familyId": "123"})
        self.assertEqual(body, '{"name":"喵","familyId":"123"}'.encode())
        canonical = f'timestamp=1700000000&uid=client&query_params={hashlib.sha256(body).hexdigest()}&apiVersion=5.0&random=abcd'
        expected = quote(base64.b64encode(hmac.new(b"secret", canonical.encode(), hashlib.sha1).digest()).decode(), safe="")
        self.assertEqual(api.signature(body, "1700000000", "client", "abcd", "secret"), expected)

    def test_empty_object_is_not_missing_body(self):
        self.assertNotEqual(api.signature(b"{}", "1", "u", "r", "s"), api.signature(None, "1", "u", "r", "s"))

class ClientTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.platform_key = rsa.generate_private_key(public_exponent=65537, key_size=1024)
        self.negotiations = 0
        self.calls = []
        self.next_code = None
        self.family_response = [{"id": "f1"}, {"id": "f2"}]
        self.device_response = [{"deviceId": "device-1", "deviceName": "Cat", "productId": "p1"}]
        self.property_response = [{"dpid": "UV", "value": "true", "time_stamp": "123"}]
        self.client = api.MiaoxiangClient("https://example.invalid", "test-token", "tenant", self.transport)

    async def transport(self, url, body, headers):
        self.calls.append(url)
        data = json.loads(body)
        if url.endswith('/system/time'):
            return {"code": 0, "data": str(int(time.time() * 1000))}
        if url.endswith('/findPublicKey'):
            public = self.platform_key.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo).decode()
            return {"code": 0, "data": public}
        if url.endswith('/generateKeyPair'):
            self.negotiations += 1
            challenge = self.platform_key.decrypt(base64.b64decode(data['value']), padding.PKCS1v15())
            self.assertEqual(len(challenge), 32)
            public = serialization.load_pem_public_key(data['clientPublicKey'].encode())
            payload = b'{"clientId":"test-client","secret":"test-secret","expires_in":7200}'
            encrypted = public.encrypt(payload, padding.PKCS1v15())
            return {"code": 0, "data": base64.b64encode(encrypted).decode()}
        self.assertEqual(headers['token'], 'test-token')
        self.assertEqual(headers['sig'], api.signature(body, headers['timestamp'], headers['uid'], headers['random'], 'test-secret'))
        if self.next_code:
            code, self.next_code = self.next_code, None
            return {'code': code}
        if url.endswith('/familyList'):
            return {'code': 0, 'data': self.family_response}
        if url.endswith('/queryReportLogs'):
            self.assertEqual(data['limit'], 1)
            self.assertEqual(data['offset'], 0)
            self.assertEqual(data['deviceId'], 'device-1')
            return {'code': 0, 'data': self.property_response}
        self.assertIn(data['familyId'], ['f1', 'f2'])
        return {'code': 0, 'data': self.device_response}

    async def test_negotiate_inventory_and_deduplicate(self):
        devices = await self.client.devices()
        self.assertEqual(len(devices), 1)
        self.assertEqual(devices[0]['familyId'], 'f1')
        await self.client.devices()
        self.assertEqual(self.negotiations, 1)

    async def test_signing_error_retries_once(self):
        self.next_code = 30031
        self.assertEqual(len(await self.client.devices()), 1)
        self.assertEqual(self.negotiations, 2)

    async def test_expiry_renegotiates(self):
        await self.client.devices()
        self.client._expires_at = 0
        await self.client.devices()
        self.assertEqual(self.negotiations, 2)

    async def test_auth_error(self):
        self.next_code = 34
        with self.assertRaises(api.AuthenticationError):
            await self.client.devices()

    async def test_unknown_schema_is_not_empty_success(self):
        self.family_response = {'records': []}
        with self.assertRaises(api.ProtocolError):
            await self.client.devices()

    async def test_missing_device_identity(self):
        self.device_response = [{'id': 'wrong-kind-of-id'}]
        with self.assertRaises(api.ProtocolError):
            await self.client.devices()

    async def test_concurrent_calls_share_negotiation(self):
        await asyncio.gather(self.client.devices(), self.client.devices())
        self.assertEqual(self.negotiations, 1)

    async def test_property_history_preserves_boolean_strings_and_report_time(self):
        device = self.device_response[0]
        values, timestamps = await self.client.fountain_properties(device, ('UV',))
        self.assertEqual(values, {'UV': 'true'})
        self.assertEqual(timestamps, {'UV': '123'})

    async def test_absent_property_is_not_a_default_value(self):
        self.property_response = []
        values, timestamps = await self.client.fountain_properties(self.device_response[0], ('UV',))
        self.assertEqual(values, {})
        self.assertEqual(timestamps, {})

    async def test_malformed_property_response_fails(self):
        self.property_response = {'items': []}
        with self.assertRaises(api.ProtocolError):
            await self.client.fountain_properties(self.device_response[0], ('UV',))

class LatestPropertyTests(unittest.IsolatedAsyncioTestCase):
    async def test_latest_unknown_timestamp_is_not_epoch(self):
        async def transport(*args): raise AssertionError('Unexpected transport')
        client = api.MiaoxiangClient('https://example.invalid', 'test', 'test', transport)
        async def request(*args):
            return [{'deviceId': 'one', 'property': 'UV', 'value': 1, 'timestamp': '0'}]
        client.request = request
        values, times = await client.latest_properties({'deviceId': 'one', 'productId': '982443e6'})
        self.assertEqual(values, {'UV': 1})
        self.assertIsNone(times['UV'])
        with self.assertRaises(api.ProtocolError):
            await client.latest_properties({'deviceId': 'other', 'productId': '982443e6'})

if __name__ == '__main__':
    unittest.main()
