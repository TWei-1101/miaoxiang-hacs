"""Exercise config flow, entities and unload in an isolated real HA runtime."""
import asyncio
import json
import logging
from pathlib import Path
import shutil
import tempfile

from homeassistant.core import HomeAssistant
from homeassistant.config_entries import ConfigEntries
from homeassistant import loader
from homeassistant.bootstrap import async_load_base_functionality
from homeassistant.setup import async_setup_component

ROOT = Path(__file__).resolve().parents[1]


async def main():
    config = Path(tempfile.mkdtemp(prefix='ha-check-', dir=ROOT / '.private'))
    shutil.copytree(ROOT / 'custom_components/miaoxiang', config / 'custom_components/miaoxiang', dirs_exist_ok=True)
    session = json.loads((ROOT / '.private/session.json').read_text(encoding='utf-8'))
    hass = HomeAssistant(str(config))
    loader.async_setup(hass)
    hass.config_entries = ConfigEntries(hass, {})
    try:
        assert await async_load_base_functionality(hass)
        assert await async_setup_component(hass, 'network', {})
        assert await async_setup_component(hass, 'homeassistant', {})
        result = await hass.config_entries.flow.async_init('miaoxiang', context={'source': 'user'}, data=session)
        await hass.async_block_till_done()
        if result['type'] != 'create_entry':
            raise RuntimeError('Config flow did not create an entry: ' + str(result.get('errors', result.get('reason'))))
        entry = result['result']
        entities = [state for state in hass.states.async_all() if state.entity_id.startswith(('sensor.', 'binary_sensor.', 'switch.', 'select.', 'button.'))]
        assert len(entities) == 23, f'Expected 23 entities, got {len(entities)}'
        assert not any(state.state in ('unknown', 'unavailable') for state in entities if not state.entity_id.startswith('button.')), 'Missing live states'
        # Opt-in live, reversible service test; default only loads entities.
        import os
        if os.environ.get('MIAOXIANG_TEST_CONTROL') == '1':
            from homeassistant.helpers import entity_registry as er
            registry = er.async_get(hass)
            device = entry.runtime_data.data[0]
            identity = str(device['deviceId'])
            entity_id = registry.async_get_entity_id('switch', 'miaoxiang', identity + '_indicatorSwitch_control')
            original = hass.states.get(entity_id).state
            assert original in ('on', 'off')
            try:
                await hass.services.async_call('switch', 'turn_off' if original == 'on' else 'turn_on', {'entity_id': entity_id}, blocking=True)
                assert hass.states.get(entity_id).state != original
            finally:
                await hass.services.async_call('switch', 'turn_on' if original == 'on' else 'turn_off', {'entity_id': entity_id}, blocking=True)
                assert hass.states.get(entity_id).state == original
            print('HA indicator service changed and restored successfully')
        if os.environ.get('MIAOXIANG_TEST_PUSH') == '1':
            from homeassistant.helpers import entity_registry as er
            registry = er.async_get(hass)
            coordinator = entry.runtime_data
            device = coordinator.data[0]
            identity = str(device['deviceId'])
            entity_id = registry.async_get_entity_id('switch', 'miaoxiang', identity + '_indicatorSwitch_control')
            await asyncio.wait_for(coordinator.push.connected.wait(), 15)
            original = int(hass.states.get(entity_id).state == 'on')
            original_callback = coordinator.push.on_report
            observed = asyncio.Event()
            def on_report(device_id, report):
                original_callback(device_id, report)
                if 'indicatorSwitch' in report.get('properties', {}): observed.set()
            coordinator.push.on_report = on_report
            try:
                observed.clear()
                started = asyncio.get_running_loop().time()
                await coordinator.control.write(device, {'indicatorSwitch': 1-original})
                await asyncio.wait_for(observed.wait(), 5)
                assert hass.states.get(entity_id).state == ('off' if original else 'on')
                print('External command updated HA by live push in %.2f seconds' % (asyncio.get_running_loop().time()-started), flush=True)
            finally:
                observed.clear()
                await coordinator.control.write(device, {'indicatorSwitch': original})
                await asyncio.wait_for(observed.wait(), 5)
                assert hass.states.get(entity_id).state == ('on' if original else 'off')
                coordinator.push.on_report = original_callback
                print('Live push restored original indicator state', flush=True)
        if os.environ.get('MIAOXIANG_TEST_WATER_CHANGE') == '1':
            from homeassistant.helpers import entity_registry as er
            registry = er.async_get(hass)
            identity = str(entry.runtime_data.data[0]['deviceId'])
            button_id = registry.async_get_entity_id('button', 'miaoxiang', identity + '_change_water')
            await hass.services.async_call('button', 'press', {'entity_id': button_id}, blocking=True)
            print('HA water-change service: device confirmed changing water', flush=True)
            completed = False
            from custom_components.miaoxiang.fountain import boolean
            for _ in range(12):
                await asyncio.sleep(5)
                await entry.runtime_data.async_request_refresh()
                values = entry.runtime_data.data[0]['properties']
                if boolean(values.get('state_huanshui')) is False:
                    completed = True
                    break
            assert completed, 'Water change did not complete within observation period'
            print('HA water-change service: cycle completed', flush=True)
        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()
        report = {'ha_version': __import__('homeassistant.const', fromlist=['__version__']).__version__,
                  'config_flow': 'passed', 'entity_count': len(entities), 'all_live_states_available': True,
                  'unload': 'passed'}
        (ROOT / '.private/ha-runtime-result.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
        print(json.dumps(report, indent=2))
    finally:
        await hass.async_stop()


if __name__ == '__main__':
    logging.basicConfig(level=logging.WARNING)
    asyncio.run(main())
