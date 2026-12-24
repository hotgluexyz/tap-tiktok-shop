"""Tests for the app credentials used in signed requests."""

from urllib.parse import parse_qs, urlparse

import pytest
from hotglue_etl_exceptions import InvalidCredentialsError

from tap_tiktok_shop.signing import generate_sign
from tap_tiktok_shop.tap import TapTikTokShop

OAUTH = {"client_id": "oauth-key", "client_secret": "oauth-secret"}
LEGACY = {"app_key": "legacy-key", "app_secret": "legacy-secret"}


def _prepare_shop_request(credentials):
    tap = TapTikTokShop(config={**credentials, "refresh_token": "rt"})
    stream = tap.streams["shop"]
    # Building the request would otherwise refresh the token over HTTP.
    stream.__dict__["authenticator"] = None
    return stream.prepare_request(None, None)


@pytest.mark.parametrize(
    ("credentials", "expected_key", "expected_secret"),
    [
        (OAUTH, "oauth-key", "oauth-secret"),
        (LEGACY, "legacy-key", "legacy-secret"),
        ({**LEGACY, **OAUTH}, "oauth-key", "oauth-secret"),
        ({**LEGACY, "client_id": "oauth-key"}, "legacy-key", "legacy-secret"),
    ],
)
def test_requests_are_signed_with_one_credential_pair(credentials, expected_key, expected_secret):
    url = urlparse(_prepare_shop_request(credentials).url)
    params = {name: values[0] for name, values in parse_qs(url.query).items()}

    assert params["app_key"] == expected_key
    assert params["sign"] == generate_sign(url.path, params, expected_secret)


def test_incomplete_credentials_raise_a_clear_error():
    with pytest.raises(InvalidCredentialsError, match="client_id and client_secret"):
        _prepare_shop_request({"app_key": "legacy-key", "client_secret": "oauth-secret"})
