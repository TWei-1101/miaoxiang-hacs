"""Live subscription filtering, cancellation, and reconnect behavior."""
import asyncio
import importlib.util
import json
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import AsyncMock, patch

ROOT = Path(__file__).resolve().parents[1] / 'custom_components/miaoxiang'
PACKAGE = '_miaoxiang_push_tests'
pkg = types.ModuleType(PACKAGE)
pkg.__path__ = [str(ROOT)]
sys.modules[PACKAGE] = pkg
for name in ('api', 'fountain', 'push'):
    spec = importlib.util.spec_from_file_location(PACKAGE + '.' + name, ROOT / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
push = sys.modules[PACKAGE + '.push']
api = sys.modules[PACKAGE + '.api']


class Socket:
    def __init__(self): self.sent = []; self.index = 0; self.closed = False
    async def __aenter__(self): return self
    async def __aexit__(self, *args): self.closed = True
    async def send_json(self, obj): self.sent.append(obj)
    async def receive(self):
        self.index += 1
        if self.index > 4: return types.SimpleNamespace(type=push.aiohttp.WSMsgType.CLOSED)
        payload = {'deviceId': 'one', 'messageType': 'REPORT_PROPERTY', 'properties': {'battery': 80}}
        obj = {'requestId': self.sent[0]['id'], 'payload': payload}
        if self.index == 1: obj['requestId'] = 'unsubscribed'
        if self.index == 2: payload['deviceId'] = 'other'
        if self.index == 3: payload['messageType'] = 'WRITE_PROPERTY_REPLY'
        return types.SimpleNamespace(type=push.aiohttp.WSMsgType.TEXT, data=json.dumps(obj))


class PushTests(unittest.IsolatedAsyncioTestCase):
    async def test_subscribes_read_only_and_filters_unrelated_messages(self):
        ws = Socket()
        class Client:
            async def websocket_token(self): return 'test-token'
        class Session:
            def ws_connect(self, *args, **kwargs): return ws
        reports = []
        stream = push.FountainPush(Client(), Session(), lambda: [{'deviceId': 'one', 'productId': '982443e6'}], lambda *args: reports.append(args))
        await stream._listen()
        self.assertEqual(len(reports), 1)
        self.assertEqual(reports[0][0], 'one')
        self.assertEqual(ws.sent[0]['topic'], '/device/982443e6/one/**')
        self.assertNotIn('properties', ws.sent[0]['parameter'])
        self.assertTrue(ws.closed)

    async def test_network_failure_reconnects_after_backoff_and_cancels(self):
        stream = push.FountainPush(None, None, lambda: [], lambda *args: None)
        stream._listen = AsyncMock(side_effect=api.ApiError('offline'))
        stream.connected.set()
        with patch.object(push.asyncio, 'sleep', new=AsyncMock(side_effect=asyncio.CancelledError)) as sleep:
            with self.assertRaises(asyncio.CancelledError): await stream.run()
            sleep.assert_awaited_once_with(2)
        self.assertFalse(stream.connected.is_set())

    async def test_auth_failure_waits_longer_without_busy_retry(self):
        stream = push.FountainPush(None, None, lambda: [], lambda *args: None)
        stream._listen = AsyncMock(side_effect=api.AuthenticationError('expired'))
        with patch.object(push.asyncio, 'sleep', new=AsyncMock(side_effect=asyncio.CancelledError)) as sleep:
            with self.assertRaises(asyncio.CancelledError): await stream.run()
            sleep.assert_awaited_once_with(60)

    async def test_unload_cancellation_is_not_retried(self):
        stream = push.FountainPush(None, None, lambda: [], lambda *args: None)
        stream._listen = AsyncMock(side_effect=asyncio.CancelledError)
        with patch.object(push.asyncio, 'sleep', new=AsyncMock()) as sleep:
            with self.assertRaises(asyncio.CancelledError): await stream.run()
            sleep.assert_not_called()

if __name__ == '__main__': unittest.main()
