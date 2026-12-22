"""Ripple cloud API client (HA side).

Authenticates against the Ripple management server and fetches the account's
devices + entities. Control writes go to /user/api/entities/{id}/set, which the
server relays to the device.

Two ways in:
  * a link code (v0.5.0): the owner gets a one-time code in the Ripple app or
    portal, `redeem_link_code` trades it for a session token, and the token is
    sent as the portal_session cookie on every call. Works for every account,
    including ones made with Sign in with Apple or Google (no password).
  * email + password: logs in and keeps the portal_session cookie in a private
    cookie jar, logging in again when the session ends.
"""
from __future__ import annotations

from typing import Any

import aiohttp


class RippleAuthError(Exception):
    """Credentials missing or rejected."""


class RippleRateLimited(Exception):
    """Too many wrong link codes from this address; wait and get a new code."""


class RippleApiError(Exception):
    """Network / server error."""


async def redeem_link_code(server_url: str, code: str) -> dict:
    """Trade a link code for a session token.

    Returns {"customer_id", "session_token", "account"}. The code works once.
    """
    base = (server_url or "").rstrip("/")
    try:
        async with aiohttp.ClientSession(cookie_jar=aiohttp.DummyCookieJar()) as session:
            async with session.post(f"{base}/user/auth/ha-link", json={"code": code}) as resp:
                if resp.status == 401:
                    raise RippleAuthError("Invalid or expired link code")
                if resp.status == 429:
                    raise RippleRateLimited("Too many wrong codes")
                resp.raise_for_status()
                data = await resp.json()
    except aiohttp.ClientError as err:
        raise RippleApiError(str(err)) from err
    if not data.get("session_token"):
        raise RippleApiError("The server sent no session token")
    return {
        "customer_id": str(data.get("customer_id", "")),
        "session_token": str(data["session_token"]),
        "account": str(data.get("account") or "Ripple"),
    }


class RippleApiClient:
    def __init__(
        self,
        server_url: str,
        email: str | None = None,
        password: str | None = None,
        token: str | None = None,
    ) -> None:
        self._base = (server_url or "").rstrip("/")
        self._email = email
        self._password = password
        self._token = token
        if token:
            # The token IS the session: send it ourselves, keep no cookie jar.
            self._session = aiohttp.ClientSession(
                cookie_jar=aiohttp.DummyCookieJar(),
                headers={"Cookie": f"portal_session={token}"},
            )
        else:
            # Private session with its own cookie jar (holds portal_session).
            self._session = aiohttp.ClientSession()
        self._authed = False

    async def close(self) -> None:
        await self._session.close()

    async def login(self) -> str:
        """Authenticate; returns customer_id."""
        if self._token:
            return await self._check_token()
        if not self._email or not self._password:
            raise RippleAuthError("Missing account email/password")
        try:
            async with self._session.post(
                f"{self._base}/user/auth/login",
                json={"email": self._email, "password": self._password},
            ) as resp:
                if resp.status == 401:
                    raise RippleAuthError("Invalid email or password")
                if resp.status == 403:
                    raise RippleAuthError("Account is disabled")
                resp.raise_for_status()
                self._authed = True
                data = await resp.json()
                return str(data.get("customer_id", ""))
        except aiohttp.ClientError as err:
            raise RippleApiError(str(err)) from err

    async def _check_token(self) -> str:
        """Link-code mode: the token either works or the link is gone."""
        try:
            async with self._session.get(f"{self._base}/user/auth/me") as resp:
                if resp.status in (401, 403):
                    raise RippleAuthError("Home Assistant was disconnected from this Ripple account")
                resp.raise_for_status()
                self._authed = True
                data = await resp.json()
                return str(data.get("id", ""))
        except aiohttp.ClientError as err:
            raise RippleApiError(str(err)) from err

    async def _refused(self) -> None:
        """A call came back 401/403: log in again, or (link-code mode) report the lost link."""
        self._authed = False
        if self._token:
            raise RippleAuthError("Home Assistant was disconnected from this Ripple account")
        await self.login()

    async def _get(self, path: str) -> Any:
        if not self._authed:
            await self.login()
        try:
            async with self._session.get(f"{self._base}{path}") as resp:
                if resp.status in (401, 403):
                    await self._refused()
                    async with self._session.get(f"{self._base}{path}") as resp2:
                        resp2.raise_for_status()
                        return await resp2.json()
                resp.raise_for_status()
                return await resp.json()
        except aiohttp.ClientError as err:
            raise RippleApiError(str(err)) from err

    async def get_bundle(self, _retry: bool = True) -> tuple[list[dict], list[dict]]:
        """One-request consolidated feed: (devices, entities).

        Falls back to the two legacy endpoints if the server predates
        /user/api/ha/entities."""
        if not self._authed:
            await self.login()
        try:
            async with self._session.get(f"{self._base}/user/api/ha/entities") as resp:
                if resp.status == 404:
                    return await self.get_devices(), await self.get_entities()
                if resp.status in (401, 403):
                    # Log in again once. Still refused after that = an auth failure, not an endless loop.
                    if not _retry:
                        raise RippleAuthError("The Ripple server refused this account")
                    await self._refused()
                    return await self.get_bundle(_retry=False)
                resp.raise_for_status()
                data = await resp.json()
                return data.get("devices", []) or [], data.get("entities", []) or []
        except aiohttp.ClientError as err:
            raise RippleApiError(str(err)) from err

    async def get_devices(self) -> list[dict]:
        data = await self._get("/user/api/devices")
        if isinstance(data, dict):
            return data.get("devices", []) or []
        return data or []

    async def get_entities(self) -> list[dict]:
        data = await self._get("/user/api/entities")
        return data if isinstance(data, list) else []

    async def set_entity(self, entity_id: str, value: Any) -> bool:
        """Relay a control command: HA -> server -> device."""
        if not self._authed:
            await self.login()
        try:
            async with self._session.post(
                f"{self._base}/user/api/entities/{entity_id}/set",
                json={"value": value},
            ) as resp:
                if resp.status >= 400:
                    # The server says why in "detail" ("Map a probe to this zone first.", ...): pass that on.
                    detail = None
                    try:
                        detail = (await resp.json()).get("detail")
                    except (aiohttp.ClientError, ValueError, AttributeError):
                        pass
                    raise RippleApiError(str(detail) if detail else f"Ripple refused this ({resp.status})")
                return True
        except aiohttp.ClientError as err:
            raise RippleApiError(str(err)) from err
