"""TikTokShop Authentication."""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

import requests
from hotglue_etl_exceptions import InvalidCredentialsError
from hotglue_singer_sdk.authenticators import OAuthAuthenticator, SingletonMeta
from hotglue_singer_sdk.helpers._util import utc_now
from hotglue_singer_sdk.streams import Stream as RESTStreamBase
from typing_extensions import override

# Absolute Unix expiry timestamps are well above this; relative TTLs are not.
_ABSOLUTE_EXPIRY_THRESHOLD = 1_000_000_000


def get_app_credentials(config: Mapping[str, Any]) -> tuple[str, str]:
    """Return the app key and secret, preferring the names Hotglue saves after OAuth."""
    for key_name, secret_name in (("client_id", "client_secret"), ("app_key", "app_secret")):
        if config.get(key_name) and config.get(secret_name):
            return config[key_name], config[secret_name]
    raise InvalidCredentialsError(
        "Missing TikTok Shop app credentials: set client_id and client_secret, "
        "or app_key and app_secret."
    )


class TikTokShopAuthenticator(OAuthAuthenticator, metaclass=SingletonMeta):
    """Authenticator that refreshes seller tokens and sets x-tts-access-token."""

    def __init__(
        self,
        stream: RESTStreamBase,
        auth_endpoint: str | None = None,
        oauth_scopes: str | None = None,
        default_expiration: int | None = None,
        config_file: str | None = None,
    ) -> None:
        super().__init__(
            stream=stream,
            auth_endpoint=auth_endpoint,
            oauth_scopes=oauth_scopes,
            default_expiration=default_expiration,
            config_file=config_file,
        )
        if self.config.get("access_token"):
            self.access_token = self.config["access_token"]
        if self.config.get("refresh_token"):
            self.refresh_token = self.config["refresh_token"]
        if self.config.get("expires_in"):
            self.expires_in = int(self.config["expires_in"])
            self.last_refreshed = utc_now()

    @override
    @property
    def oauth_request_body(self) -> dict:
        """Query params for ``GET /api/v2/token/refresh``."""
        refresh_token = self.config.get("refresh_token")
        if not refresh_token:
            raise InvalidCredentialsError(
                "Missing refresh_token in config; cannot refresh TikTok Shop access token."
            )
        app_key, app_secret = get_app_credentials(self.config)
        return {
            "app_key": app_key,
            "app_secret": app_secret,
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
        }

    @override
    @property
    def auth_headers(self) -> dict:
        """Attach the seller access token as ``x-tts-access-token``."""
        parent_headers = super().auth_headers  # refreshes when expired
        headers = {
            key: value
            for key, value in parent_headers.items()
            if key.lower() != "authorization"
        }
        headers["x-tts-access-token"] = self.access_token
        return headers

    @override
    def update_access_token_locally(self) -> None:
        """Refresh tokens using TikTok Shop's v2 token endpoint."""
        request_time = utc_now()
        try:
            token_response = requests.get(
                self.auth_endpoint,
                params=self.oauth_request_payload,
                timeout=30,
            )
        except requests.RequestException:
            # The original error includes the URL, which contains the app secret.
            raise requests.ConnectionError(
                "Unable to reach the TikTok Shop token endpoint."
            ) from None

        if not token_response.ok:
            raise InvalidCredentialsError(
                f"Failed OAuth login, HTTP status {token_response.status_code}, "
                f"response was '{token_response.text}'."
            )

        token_json = token_response.json()
        if token_json.get("code") not in (0, None):
            raise InvalidCredentialsError(
                f"Failed OAuth login, response was '{token_response.text}'."
            )

        data = token_json.get("data") or token_json
        access_token = data.get("access_token")
        if not access_token:
            raise InvalidCredentialsError(
                f"OAuth response missing access_token: '{token_response.text}'."
            )

        self.logger.info("OAuth authorization attempt was successful.")
        self.access_token = access_token
        self.last_refreshed = request_time

        expires = data.get("access_token_expire_in", data.get("expires_in"))
        if expires is None:
            expires = self._default_expiration
        if expires is None:
            self.logger.debug(
                "No access token expiry in OAuth response and no "
                "default_expiration set. Token will be treated as if it never expires."
            )
            self.expires_in = None
        else:
            expires_int = int(expires)
            # TikTok returns an absolute Unix expiry; standard OAuth uses relative seconds.
            if expires_int < _ABSOLUTE_EXPIRY_THRESHOLD:
                self.expires_in = expires_int + int(request_time.timestamp())
            else:
                self.expires_in = expires_int

        self._tap._config["access_token"] = self.access_token
        self._tap._config["expires_in"] = self.expires_in
        if data.get("refresh_token"):
            self.logger.info("OAuth refresh token was rotated and persisted.")
            self._tap._config["refresh_token"] = data["refresh_token"]
            self.refresh_token = data["refresh_token"]

        if self._tap.config_file is not None:
            with open(self._tap.config_file, "w", encoding="utf-8") as outfile:
                json.dump(self._tap._config, outfile, indent=4)
