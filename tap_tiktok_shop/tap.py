"""TikTokShop tap class."""

from __future__ import annotations

from typing import Any

from hotglue_singer_sdk import Stream, Tap
from hotglue_singer_sdk import typing as th
from hotglue_singer_sdk.authenticators import OAuthAuthenticator
from typing_extensions import override

from tap_tiktok_shop.auth import TikTokShopAuthenticator
from tap_tiktok_shop.streams import (
    OrdersStream,
    ProductCategoriesStream,
    ProductsStream,
    ShopStream,
    WarehousesStream,
)

STREAM_TYPES = [
    ShopStream,
    ProductsStream,
    OrdersStream,
    ProductCategoriesStream,
    WarehousesStream,
]


class TapTikTokShop(Tap):
    """Singer tap for TikTokShop."""

    name = "tap-tiktok-shop"

    config_jsonschema = th.PropertiesList(
        th.Property(
            "client_id",
            th.StringType,
            description="TikTok Shop App Key",
        ),
        th.Property(
            "client_secret",
            th.StringType,
            description="TikTok Shop App Secret (used to sign API requests)",
        ),
        th.Property(
            "app_key",
            th.StringType,
            description="Legacy name for client_id",
        ),
        th.Property(
            "app_secret",
            th.StringType,
            description="Legacy name for client_secret",
        ),
        th.Property(
            "access_token",
            th.StringType,
            description="Seller access token sent as x-tts-access-token (refreshed when expired)",
        ),
        th.Property(
            "refresh_token",
            th.StringType,
            required=True,
            description="OAuth refresh token used to obtain a new access token",
        ),
        th.Property(
            "expires_in",
            th.IntegerType,
            description="Unix timestamp when the current access token expires",
        ),
        th.Property(
            "shop_id",
            th.StringType,
            description="TikTok Shop ID (limits child streams to this shop when set)",
        ),
        th.Property(
            "shop_cipher",
            th.StringType,
            description=(
                "Optional shop cipher override. When unset, child streams resolve "
                "cipher from the shop parent stream."
            ),
        ),
        th.Property(
            "category_version",
            th.StringType,
            description=(
                "Category tree version for product_categories (v1 or v2). "
                "When unset, inferred from shop region (v2 for US/EU/SEA)."
            ),
        ),
        th.Property(
            "start_date",
            th.DateTimeType,
            description="The earliest record date to sync",
            default="2000-01-01T00:00:00Z",
        ),
        th.Property(
            "api_url",
            th.StringType,
            description="Base URL for the TikTokShop API",
            default="https://open-api.tiktokglobalshop.com",
        ),
    ).to_dict()

    @override
    def discover_streams(self) -> list[Stream]:
        """Return a list of discovered streams."""
        return [stream_class(tap=self) for stream_class in STREAM_TYPES]

    @classmethod
    def access_token_support(
        cls,
        connector: Any = None,
    ) -> tuple[type[OAuthAuthenticator], str]:
        """Return the authenticator class and OAuth token endpoint.

        Returns:
            A tuple with the authenticator class and the OAuth token endpoint URL.
        """
        # Token refresh via POST https://auth.tiktok-shops.com/api/token/refreshToken
        return (
            TikTokShopAuthenticator,
            "https://auth.tiktok-shops.com/api/token/refreshToken",
        )


if __name__ == "__main__":
    TapTikTokShop.cli()
