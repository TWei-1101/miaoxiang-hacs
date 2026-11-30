"""Command validation, acknowledgement semantics, and device identity checks."""
import asyncio
import importlib.util
from pathlib import Path
import sys
import types
import unittest

ROOT = Path(__file__).resolve().parents[1] / 'custom_components/miaoxiang'
PACKAGE = '_miaoxiang_control_tests'
package = types.ModuleType(PACKAGE)
package.__path__ = [str(ROOT)]
sys.modules[PACKAGE] = package
for name in ('api', 'fountain', 'control'):
    spec = importlib.util.spec_from_file_location(PACKAGE + '.' + name, ROOT / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
control = sys.modules[PACKAGE + '.control']
ApiError = sys.modules[PACKAGE + '.api'].ApiError
DEVICE = {'deviceId': 'test-device', 'productId': '982443e6', 'onLineState': 1}


class ControlTests(unittest.TestCase):
    def test_rejects_unsupported_or_offline_commands(self):
        for properties in ({'restart': 1}, {'indicatorSwitch': True}, {'warm_state': 3}, {}, {'UV': 1, 'ai_huanshui': 1}):
            with self.assertRaises(ApiError):
                control.validate_command(DEVICE, properties)
        with self.assertRaises(ApiError):
            control.validate_command({**DEVICE, 'onLineState': 0}, {'UV': 1})

    def test_report_must_match_device_type_and_value(self):
        payload = {'deviceId': 'test-device', 'messageType': 'REPORT_PROPERTY', 'properties': {'UV': 'true'}}
        self.assertTrue(control.report_matches(payload, 'test-device', {'UV': 1}))
        self.assertFalse(control.report_matches(payload, 'other', {'UV': 1}))
        self.assertFalse(control.report_matches({**payload, 'messageType': 'WRITE_PROPERTY_REPLY'}, 'test-device', {'UV': 1}))
        self.assertFalse(control.report_matches(payload, 'test-device', {'UV': 0}))
        self.assertFalse(control.report_matches(payload, 'test-device', {'indicatorSwitch': 0}))

    def test_heating_and_water_toggle_reports(self):
        payload = {'deviceId': 'test-device', 'messageType': 'REPORT_PROPERTY', 'properties': {'warm_state': '2', 'now_huanshui': False}}
        self.assertTrue(control.report_matches(payload, 'test-device', {'warm_state': 2}))
        self.assertTrue(control.report_matches(payload, 'test-device', {'now_huanshui': 0}))
        self.assertFalse(control.report_matches(payload, 'test-device', {'now_huanshui': 1}))
        payload['properties']['state_huanshui'] = 1
        self.assertTrue(control.report_matches(payload, 'test-device', {'now_huanshui': 1}))


class FakeSocket:
    def __init__(self, report):
        self.sent = []
        self.report = report
    async def __aenter__(self): return self
    async def __aexit__(self, *args): pass
    async def send_json(self, data): self.sent.append(data)
    def __aiter__(self): return self.messages()
    async def messages(self):
        import json
        request = self.sent[1]['id']
        yield types.SimpleNamespace(type=control.aiohttp.WSMsgType.TEXT, data=json.dumps({'requestId': request, 'type': 'result', 'payload': {'success': True, 'code': 'REQUEST_HANDLING', 'messageId': 'command-id'}}))
        yield types.SimpleNamespace(type=control.aiohttp.WSMsgType.TEXT, data=json.dumps({'requestId': request, 'type': 'complete'}))
        if self.report == 'reply':
            yield types.SimpleNamespace(type=control.aiohttp.WSMsgType.TEXT, data=json.dumps({'requestId': self.sent[0]['id'], 'type': 'result', 'payload': {'deviceId': 'test-device', 'messageType': 'WRITE_PROPERTY_REPLY', 'messageId': 'command-id', 'success': True}}))
        elif self.report:
            yield types.SimpleNamespace(type=control.aiohttp.WSMsgType.TEXT, data=json.dumps({'requestId': self.sent[0]['id'], 'type': 'result', 'payload': {'deviceId': 'test-device', 'messageType': 'REPORT_PROPERTY', 'properties': {'UV': True}}}))


class WireTests(unittest.IsolatedAsyncioTestCase):
    async def test_queue_ack_alone_is_not_success_and_no_write_retry(self):
        for reported in (False, True, 'reply'):
            ws = FakeSocket(reported)
            class Client:
                base_url = 'https://api-us.marsgate.com'
                async def websocket_token(self): return 'test-token'
                async def latest_properties(self, device): return {'UV': int(reported == 'reply')}, {}
            class Session:
                def ws_connect(self, *args, **kwargs): return ws
            writer = control.FountainControl(Client(), Session())
            if reported:
                await writer.write(DEVICE, {'UV': 1})
            else:
                with self.assertRaises(ApiError): await writer.write(DEVICE, {'UV': 1})
            self.assertEqual(len(ws.sent), 2)
            self.assertEqual(ws.sent[1]['parameter']['messageType'], 'WRITE_PROPERTY')


if __name__ == '__main__': unittest.main()
