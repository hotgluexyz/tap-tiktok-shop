"""HTTP API client (REST), including TikTokShopStream base class."""

from __future__ import annotations

import json
import time
from functools import cached_property
from typing import Any
from urllib.parse import urlparse

import requests
from hotglue_singer_sdk.authenticators import APIAuthenticatorBase
from hotglue_singer_sdk.helpers.jsonpath import extract_jsonpath
from hotglue_singer_sdk.streams import RESTStream
from typing_extensions import override

from tap_tiktok_shop.auth import get_app_credentials
from tap_tiktok_shop.signing import generate_sign


class TikTokShopStream(RESTStream):
    """TikTokShop stream class."""

    records_jsonpath = "$.data[*]"
    next_page_token_jsonpath = None

    @override
    @property
    def url_base(self) -> str:
        """Return the API URL root, configurable via the ``api_url`` tap setting."""
        return self.config.get("api_url", "https://open-api.tiktokglobalshop.com")

    @override
    @cached_property
    def authenticator(self) -> APIAuthenticatorBase:
        """Return the OAuth authenticator (refreshes and sets x-tts-access-token)."""
        authenticator_cls, auth_endpoint = self._tap.access_token_support(self._tap)
        return authenticator_cls(self, auth_endpoint=auth_endpoint)

    @override
    @property
    def http_headers(self) -> dict:
        """Return the http headers needed."""
        return {
            "Content-Type": "application/json",
        }

    @override
    def get_next_page_token(
        self,
        response: requests.Response,
        previous_token: Any | None,
    ) -> Any | None:
        """Return token identifying next page or None if all records have been read."""
        if self.next_page_token_jsonpath:
            all_matches = extract_jsonpath(
                self.next_page_token_jsonpath,
                response.json(),
            )
            return next(iter(all_matches), None) or None
        return None

    @override
    def get_url_params(
        self,
        context: dict | None,
        next_page_token: Any | None,
    ) -> dict[str, Any]:
        """Return stream-specific query params (signing params added in prepare_request)."""
        return {}

    @override
    def prepare_request(
        self,
        context: dict | None,
        next_page_token: Any | None,
    ) -> requests.PreparedRequest:
        """Build a signed TikTok Shop request with app_key, timestamp, and sign."""
        http_method = self.rest_method
        url = self.get_url(context)
        params = dict(self.get_url_params(context, next_page_token))
        request_data = self.prepare_request_payload(context, next_page_token)
        headers = self.http_headers

        app_key, app_secret = get_app_credentials(self.config)
        params.setdefault("app_key", app_key)
        params.setdefault("timestamp", str(int(time.time())))

        # Compact JSON so the signed body matches the bytes we send.
        body_str: str | None = None
        data: bytes | None = None
        if request_data is not None:
            body_str = json.dumps(
                request_data,
                separators=(",", ":"),
                ensure_ascii=False,
            )
            data = body_str.encode("utf-8")

        params["sign"] = generate_sign(
            urlparse(url).path,
            params,
            app_secret,
            body=body_str,
        )

        return self.build_prepared_request(
            method=http_method,
            url=url,
            params=params,
            headers=headers,
            data=data,
        )

    @override
    def prepare_request_payload(
        self,
        context: dict | None,
        next_page_token: Any | None,
    ) -> dict | None:
        """Prepare the data payload for the REST API request."""
        return None
