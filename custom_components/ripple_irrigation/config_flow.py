"""Config flow: connect a Ripple account with a link code, or with email and password."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResult

from .api import (
    RippleApiClient,
    RippleAuthError,
    RippleRateLimited,
    redeem_link_code,
)
from .const import (
    CONF_CODE,
    CONF_EMAIL,
    CONF_PASSWORD,
    CONF_SERVER_URL,
    CONF_TOKEN,
    DEFAULT_SERVER_URL,
    DOMAIN,
)


class RippleConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Connect a Ripple account."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Choose how to connect. A link code works for every account."""
        return self.async_show_menu(
            step_id="user", menu_options=["link_code", "password"]
        )

    async def _redeem(
        self, user_input: dict[str, Any], errors: dict[str, str]
    ) -> tuple[str, dict[str, Any]] | None:
        """Trade the typed code for a token. Returns (customer_id, entry data + title) or None with `errors` set."""
        server = user_input.get(CONF_SERVER_URL, DEFAULT_SERVER_URL)
        try:
            got = await redeem_link_code(server, user_input[CONF_CODE])
        except RippleAuthError:
            errors["base"] = "invalid_code"
        except RippleRateLimited:
            errors["base"] = "too_many_codes"
        except Exception:  # noqa: BLE001 — surface as cannot_connect
            errors["base"] = "cannot_connect"
        else:
            return got["customer_id"], {
                "title": got["account"],
                "data": {CONF_SERVER_URL: server, CONF_TOKEN: got["session_token"]},
            }
        return None

    async def async_step_link_code(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        errors: dict[str, str] = {}

        if user_input is not None:
            got = await self._redeem(user_input, errors)
            if got is not None:
                customer_id, entry = got
                await self.async_set_unique_id(customer_id)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title=entry["title"], data=entry["data"])

        schema = vol.Schema(
            {
                vol.Required(CONF_CODE): str,
                vol.Optional(CONF_SERVER_URL, default=DEFAULT_SERVER_URL): str,
            }
        )
        return self.async_show_form(
            step_id="link_code", data_schema=schema, errors=errors
        )

    async def async_step_password(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        errors: dict[str, str] = {}

        if user_input is not None:
            client = RippleApiClient(
                user_input.get(CONF_SERVER_URL, DEFAULT_SERVER_URL),
                user_input[CONF_EMAIL],
                user_input[CONF_PASSWORD],
            )
            try:
                customer_id = await client.login()
            except RippleAuthError:
                errors["base"] = "invalid_auth"
            except Exception:  # noqa: BLE001 — surface as cannot_connect
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(customer_id or user_input[CONF_EMAIL])
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=user_input[CONF_EMAIL], data=user_input
                )
            finally:
                await client.close()

        schema = vol.Schema(
            {
                vol.Required(CONF_EMAIL): str,
                vol.Required(CONF_PASSWORD): str,
                vol.Optional(CONF_SERVER_URL, default=DEFAULT_SERVER_URL): str,
            }
        )
        return self.async_show_form(
            step_id="password", data_schema=schema, errors=errors
        )

    async def async_step_reauth(
        self, entry_data: dict[str, Any]
    ) -> FlowResult:
        """The account stopped accepting us (disconnected, or the password changed): ask for a link code."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        errors: dict[str, str] = {}
        entry = self.hass.config_entries.async_get_entry(self.context["entry_id"])

        if user_input is not None and entry is not None:
            typed = {
                CONF_CODE: user_input[CONF_CODE],
                CONF_SERVER_URL: entry.data.get(CONF_SERVER_URL, DEFAULT_SERVER_URL),
            }
            got = await self._redeem(typed, errors)
            if got is not None:
                customer_id, new = got
                # An entry made with email + password on an old server may carry the email as its id.
                if entry.unique_id and "@" not in entry.unique_id and entry.unique_id != customer_id:
                    errors["base"] = "wrong_account"
                else:
                    self.hass.config_entries.async_update_entry(entry, data=new["data"])
                    await self.hass.config_entries.async_reload(entry.entry_id)
                    return self.async_abort(reason="reauth_successful")

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_CODE): str}),
            errors=errors,
        )
