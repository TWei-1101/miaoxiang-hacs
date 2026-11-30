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
        entities = [state for state in hass.states.async_all() if state.entity_id.startswith(('sensor.', 'binary_sensor.'))]
        assert len(entities) == 17, f'Expected 17 entities, got {len(entities)}'
        assert not any(state.state in ('unknown', 'unavailable') for state in entities), 'Missing live states'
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
