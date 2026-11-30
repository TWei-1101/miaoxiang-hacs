"""Use Home Assistant's shared HTTP session."""
import asyncio
import aiohttp
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from .api import ApiError, AuthenticationError, MiaoxiangClient, ProtocolError
from .const import REGIONS

def make_client(hass, data):
    session = async_get_clientsession(hass)

    async def transport(url, body, headers):
        try:
            async with session.post(url, data=body, headers=headers, timeout=aiohttp.ClientTimeout(total=25), allow_redirects=False) as response:
                if response.status in (401, 403):
                    raise AuthenticationError("Cloud authentication rejected")
                if response.status != 200:
                    raise ApiError(f"Cloud HTTP status {response.status}")
                try:
                    return await response.json(content_type=None)
                except ValueError as err:
                    raise ProtocolError("Cloud returned invalid JSON") from err
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise ApiError("Unable to connect to cloud") from err

    return MiaoxiangClient(REGIONS[data["region"]], data["token"], data["customer"], transport)
