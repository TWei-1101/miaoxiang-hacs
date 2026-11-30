import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location('fountain', Path(__file__).resolve().parents[1] / 'custom_components/miaoxiang/fountain.py')
f = importlib.util.module_from_spec(spec)
spec.loader.exec_module(f)


class FountainTests(unittest.TestCase):
    def test_history_and_native_flags_agree(self):
        for value in (True, 1, '1', 'true'):
            self.assertIs(f.boolean(value), True)
        for value in (False, 0, '0', 'false'):
            self.assertIs(f.boolean(value), False)
        for value in (None, '', 'unknown', 2, '2'):
            self.assertIsNone(f.boolean(value))

    def test_invalid_numeric_values_do_not_create_measurements(self):
        for value in (None, True, 'nan', 'inf', 'unknown', 255, -1):
            self.assertIsNone(f.numeric(value, 0, 100))
        self.assertEqual(f.numeric('100', 0, 100), 100)
        self.assertEqual(f.numeric('23.5', 0, 254), 23.5)

    def test_confirmed_product_enums(self):
        self.assertEqual(f.FRESH_WATER[2], 'low')
        self.assertEqual(f.FRESH_WATER[3], 'low_soon')
        self.assertEqual(f.HEATING, {0: 'off', 1: '28_c', 2: '35_c'})
        self.assertNotIn('oneClickRestart', f.PROPERTIES)
        self.assertNotIn('now_huanshui', f.PROPERTIES)

    def test_firmware_json_nesting_and_invalid_metadata(self):
        self.assertEqual(f.firmware({'extendInfo': '{"otaInfo":"{\\"module\\":{\\"version\\":\\"1.0.34\\"}}"}'}), '1.0.34')
        for value in ('bad json', 'null', '[]', '{"otaInfo":3}'):
            self.assertIsNone(f.firmware({'extendInfo': value}))
