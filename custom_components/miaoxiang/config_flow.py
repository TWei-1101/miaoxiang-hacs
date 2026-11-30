"""Import a user's own app token and tenant header."""
import hashlib
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers import selector
from .api import ApiError, AuthenticationError, ProtocolError
from .const import DOMAIN, REGIONS
from .transport import make_client

class MiaoxiangConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            data = {key: value.strip() for key, value in user_input.items()}
            if not data.get("token") or not data.get("customer"):
                errors["base"] = "invalid_auth"
            else:
                try:
                    await make_client(self.hass, data).devices()
                except AuthenticationError:
                    errors["base"] = "invalid_auth"
                except ProtocolError:
                    errors["base"] = "unsupported_response"
                except ApiError:
                    errors["base"] = "cannot_connect"
                else:
                    if self.source == "reauth":
                        entry = self._get_reauth_entry()
                        if data["region"] != entry.data["region"] or data["customer"] != entry.data["customer"]:
                            errors["base"] = "wrong_tenant"
                        else:
                            return self.async_update_reload_and_abort(entry, data_updates=data)
                    else:
                        # No verified account identifier is available; key by a token hash.
                        identity = hashlib.sha256(f'{data["region"]}:{data["customer"]}:{data["token"]}'.encode()).hexdigest()
                        await self.async_set_unique_id(identity)
                        self._abort_if_unique_id_configured()
                        return self.async_create_entry(title=f'Miaoxiang ({data["region"]})', data=data)
        schema = vol.Schema({
            vol.Required("region", default="us"): selector.SelectSelector(selector.SelectSelectorConfig(options=list(REGIONS), mode=selector.SelectSelectorMode.DROPDOWN)),
            vol.Required("customer", default="miaoxiang_app"): str,
            vol.Required("token"): selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)),
        })
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_reauth(self, entry_data):
        return await self.async_step_user()
