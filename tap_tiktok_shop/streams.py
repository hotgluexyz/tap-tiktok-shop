"""Stream type classes for tap-tiktok-shop."""

from __future__ import annotations

from datetime import datetime
from typing import Any

import pendulum
from hotglue_singer_sdk import typing as th
from typing_extensions import override

from tap_tiktok_shop.client import TikTokShopStream

_PAGE_SIZE = 100

# US, EU, and SEA shops require category tree v2 (see Get Categories docs).
_V2_CATEGORY_REGIONS = frozenset(
    {
        "US",
        "GB",
        "IE",
        "DE",
        "FR",
        "IT",
        "ES",
        "AT",
        "BE",
        "NL",
        "PL",
        "PT",
        "GR",
        "HU",
        "CZ",
        "ID",
        "MY",
        "PH",
        "SG",
        "TH",
        "VN",
    }
)


def _as_unix_seconds(value: Any) -> int:
    """Normalize a replication bookmark or start_date to Unix seconds."""
    if isinstance(value, bool):
        raise TypeError(f"Cannot convert bool to unix timestamp: {value!r}")
    if isinstance(value, (int, float)):
        return int(value)
    if isinstance(value, datetime):
        return int(value.timestamp())
    text = str(value)
    try:
        return int(text)
    except ValueError:
        return int(pendulum.parse(text).timestamp())


class ShopStream(TikTokShopStream):
    """Authorized shops from ``GET /authorization/202309/shops``."""

    name = "shop"
    path = "/authorization/202309/shops"
    primary_keys = ["id"]
    replication_key = None
    records_jsonpath = "$.data.shops[*]"

    schema = th.PropertiesList(
        th.Property("id", th.StringType, description="Shop identifier"),
        th.Property("name", th.StringType, description="Shop name"),
        th.Property("cipher", th.StringType, description="Shop cipher"),
        th.Property("code", th.StringType, description="Shop code"),
        th.Property("region", th.StringType, description="Shop region"),
        th.Property(
            "seller_type",
            th.StringType,
            description="Seller type (e.g. LOCAL, CROSS_BORDER)",
        ),
    ).to_dict()

    @override
    def get_child_context(
        self,
        record: dict,
        context: dict | None,
    ) -> dict:
        """Pass shop cipher (and region) to child streams."""
        return {
            "shop_id": record["id"],
            "shop_cipher": record["cipher"],
            "region": record.get("region"),
        }


class ProductsStream(TikTokShopStream):
    """Products from ``POST /product/202502/products/search``."""

    name = "products"
    path = "/product/202502/products/search"
    rest_method = "POST"
    primary_keys = ["id"]
    replication_key = "update_time"
    records_jsonpath = "$.data.products[*]"
    next_page_token_jsonpath = "$.data.next_page_token"
    parent_stream_type = ShopStream
    ignore_parent_replication_key = True
    state_partitioning_keys = ["shop_id"]

    schema = th.PropertiesList(
        th.Property("id", th.StringType, description="Product ID"),
        th.Property("title", th.StringType, description="Product title"),
        th.Property("status", th.StringType, description="Product status"),
        th.Property(
            "skus",
            th.ArrayType(
                th.ObjectType(
                    th.Property("id", th.StringType),
                    th.Property("seller_sku", th.StringType),
                    th.Property(
                        "price",
                        th.ObjectType(
                            th.Property("currency", th.StringType),
                            th.Property("tax_exclusive_price", th.StringType),
                            th.Property("sale_price", th.StringType),
                            th.Property("starting_bid_price", th.StringType),
                        ),
                    ),
                    th.Property(
                        "inventory",
                        th.ArrayType(
                            th.ObjectType(
                                th.Property("warehouse_id", th.StringType),
                                th.Property("quantity", th.IntegerType),
                                th.Property("backorder_quantity", th.IntegerType),
                                th.Property("handling_time", th.IntegerType),
                            )
                        ),
                    ),
                    th.Property(
                        "list_price",
                        th.ObjectType(
                            th.Property("amount", th.StringType),
                            th.Property("currency", th.StringType),
                        ),
                    ),
                    th.Property(
                        "external_list_prices",
                        th.ArrayType(
                            th.ObjectType(
                                th.Property("source", th.StringType),
                                th.Property("amount", th.StringType),
                                th.Property("currency", th.StringType),
                            )
                        ),
                    ),
                    th.Property(
                        "pre_sale",
                        th.ObjectType(
                            th.Property("type", th.StringType),
                            th.Property(
                                "fulfillment_type",
                                th.ObjectType(
                                    th.Property(
                                        "handling_duration_days",
                                        th.IntegerType,
                                    ),
                                    th.Property("release_date", th.IntegerType),
                                ),
                            ),
                        ),
                    ),
                    th.Property(
                        "status_info",
                        th.ObjectType(
                            th.Property("status", th.StringType),
                            th.Property("deactivation_source", th.StringType),
                        ),
                    ),
                    th.Property(
                        "fees",
                        th.ArrayType(
                            th.ObjectType(
                                th.Property("type", th.StringType),
                                th.Property("amount", th.StringType),
                                th.Property("additional_attribute", th.StringType),
                            )
                        ),
                    ),
                )
            ),
            description="Product SKUs",
        ),
        th.Property(
            "sales_regions",
            th.ArrayType(th.StringType),
            description="Regions where the product is sold",
        ),
        th.Property(
            "create_time",
            th.IntegerType,
            description="Product creation time (Unix timestamp)",
        ),
        th.Property(
            "update_time",
            th.IntegerType,
            description="Product last update time (Unix timestamp)",
        ),
        th.Property(
            "product_sync_fail_reasons",
            th.ArrayType(th.StringType),
        ),
        th.Property("is_not_for_sale", th.BooleanType),
        th.Property(
            "recommended_categories",
            th.ArrayType(
                th.ObjectType(
                    th.Property("id", th.StringType),
                    th.Property("local_name", th.StringType),
                )
            ),
        ),
        th.Property("listing_quality_tier", th.StringType),
        th.Property(
            "integrated_platform_statuses",
            th.ArrayType(
                th.ObjectType(
                    th.Property("platform", th.StringType),
                    th.Property("status", th.StringType),
                )
            ),
        ),
        th.Property(
            "audit",
            th.ObjectType(
                th.Property("status", th.StringType),
                th.Property(
                    "pre_approved_reasons",
                    th.ArrayType(th.StringType),
                ),
            ),
        ),
        th.Property(
            "product_families",
            th.ArrayType(
                th.ObjectType(
                    th.Property("id", th.StringType),
                    th.Property(
                        "products",
                        th.ArrayType(
                            th.ObjectType(
                                th.Property("id", th.StringType),
                            )
                        ),
                    ),
                )
            ),
        ),
        th.Property("has_draft", th.BooleanType),
        th.Property(
            "scheduled_sale",
            th.ObjectType(
                th.Property("is_enabled_scheduled_sale", th.BooleanType),
                th.Property("schedule_sale_time", th.IntegerType),
            ),
        ),
        th.Property("product_tags", th.ArrayType(th.StringType)),
        th.Property(
            "shop_id",
            th.StringType,
            description="Parent shop ID from sync context",
        ),
    ).to_dict()

    @override
    def get_url_params(
        self,
        context: dict | None,
        next_page_token: Any | None,
    ) -> dict[str, Any]:
        """Return Search Products query params (page_size, page_token, shop_cipher)."""
        params: dict[str, Any] = {
            "page_size": _PAGE_SIZE,
            "shop_cipher": (context or {}).get("shop_cipher")
            or self.config.get("shop_cipher"),
        }
        if next_page_token:
            params["page_token"] = next_page_token
        return params

    @override
    def prepare_request_payload(
        self,
        context: dict | None,
        next_page_token: Any | None,
    ) -> dict | None:
        """Build Search Products body filters (incremental via update_time_ge)."""
        payload: dict[str, Any] = {"status": "ALL"}
        starting = self.get_starting_replication_key_value(context)
        if starting is not None:
            payload["update_time_ge"] = _as_unix_seconds(starting)
        return payload

    @override
    def get_records(self, context: dict | None):
        """Skip partitions that do not match configured shop_id, if set."""
        configured_shop_id = self.config.get("shop_id")
        if (
            configured_shop_id
            and context
            and context.get("shop_id") is not None
            and str(context.get("shop_id")) != str(configured_shop_id)
        ):
            return
        yield from super().get_records(context)


class OrdersStream(TikTokShopStream):
    """Orders from ``POST /order/202309/orders/search``."""

    name = "orders"
    path = "/order/202309/orders/search"
    rest_method = "POST"
    primary_keys = ["id"]
    replication_key = "update_time"
    records_jsonpath = "$.data.orders[*]"
    next_page_token_jsonpath = "$.data.next_page_token"
    parent_stream_type = ShopStream
    ignore_parent_replication_key = True
    state_partitioning_keys = ["shop_id"]

    schema = th.PropertiesList(
        th.Property("id", th.StringType, description="TikTok Shop order ID"),
        th.Property("buyer_message", th.StringType),
        th.Property("cancellation_initiator", th.StringType),
        th.Property("shipping_provider_id", th.StringType),
        th.Property(
            "create_time",
            th.IntegerType,
            description="Order creation time (Unix timestamp)",
        ),
        th.Property("shipping_provider", th.StringType),
        th.Property(
            "packages",
            th.ArrayType(
                th.ObjectType(
                    th.Property("id", th.StringType),
                )
            ),
        ),
        th.Property(
            "payment",
            th.ObjectType(
                th.Property("currency", th.StringType),
                th.Property("sub_total", th.StringType),
                th.Property("shipping_fee", th.StringType),
                th.Property("seller_discount", th.StringType),
                th.Property("platform_discount", th.StringType),
                th.Property("payment_platform_discount", th.StringType),
                th.Property("payment_discount_service_fee", th.StringType),
                th.Property("total_amount", th.StringType),
                th.Property("original_total_product_price", th.StringType),
                th.Property("original_shipping_fee", th.StringType),
                th.Property("shipping_fee_seller_discount", th.StringType),
                th.Property("shipping_fee_platform_discount", th.StringType),
                th.Property("shipping_fee_cofunded_discount", th.StringType),
                th.Property("tax", th.StringType),
                th.Property("small_order_fee", th.StringType),
                th.Property("shipping_fee_tax", th.StringType),
                th.Property("product_tax", th.StringType),
                th.Property("retail_delivery_fee", th.StringType),
                th.Property("buyer_service_fee", th.StringType),
                th.Property("handling_fee", th.StringType),
                th.Property("shipping_insurance_fee", th.StringType),
                th.Property("item_insurance_fee", th.StringType),
                th.Property("item_insurance_tax", th.StringType),
                th.Property("distance_shipping_fee", th.StringType),
                th.Property("distance_fee", th.StringType),
            ),
        ),
        th.Property(
            "recipient_address",
            th.ObjectType(
                th.Property("full_address", th.StringType),
                th.Property("phone_number", th.StringType),
                th.Property("name", th.StringType),
                th.Property("first_name", th.StringType),
                th.Property("last_name", th.StringType),
                th.Property("first_name_local_script", th.StringType),
                th.Property("last_name_local_script", th.StringType),
                th.Property("address_detail", th.StringType),
                th.Property("address_line1", th.StringType),
                th.Property("address_line2", th.StringType),
                th.Property("address_line3", th.StringType),
                th.Property("address_line4", th.StringType),
                th.Property(
                    "district_info",
                    th.ArrayType(
                        th.ObjectType(
                            th.Property("address_level_name", th.StringType),
                            th.Property("address_name", th.StringType),
                            th.Property("address_level", th.StringType),
                            th.Property("iso_code", th.StringType),
                        )
                    ),
                ),
                th.Property(
                    "delivery_preferences",
                    th.ObjectType(
                        th.Property("drop_off_location", th.StringType),
                    ),
                ),
                th.Property("postal_code", th.StringType),
                th.Property("region_code", th.StringType),
                th.Property("post_town", th.StringType),
            ),
        ),
        th.Property("status", th.StringType, description="Order status"),
        th.Property("fulfillment_type", th.StringType),
        th.Property("delivery_type", th.StringType),
        th.Property("paid_time", th.IntegerType),
        th.Property("rts_sla_time", th.IntegerType),
        th.Property("tts_sla_time", th.IntegerType),
        th.Property("cancel_reason", th.StringType),
        th.Property(
            "update_time",
            th.IntegerType,
            description="Order last update time (Unix timestamp)",
        ),
        th.Property("payment_method_name", th.StringType),
        th.Property("rts_time", th.IntegerType),
        th.Property("tracking_number", th.StringType),
        th.Property("split_or_combine_tag", th.StringType),
        th.Property("has_updated_recipient_address", th.BooleanType),
        th.Property("cancel_order_sla_time", th.IntegerType),
        th.Property("warehouse_id", th.StringType),
        th.Property("request_cancel_time", th.IntegerType),
        th.Property("shipping_type", th.StringType),
        th.Property("user_id", th.StringType),
        th.Property("seller_note", th.StringType),
        th.Property("delivery_sla_time", th.IntegerType),
        th.Property("is_cod", th.BooleanType),
        th.Property("delivery_option_id", th.StringType),
        th.Property("cancel_time", th.IntegerType),
        th.Property("need_upload_invoice", th.StringType),
        th.Property("delivery_option_name", th.StringType),
        th.Property("cpf", th.StringType),
        th.Property(
            "line_items",
            th.ArrayType(
                th.ObjectType(
                    th.Property("id", th.StringType),
                    th.Property("sku_id", th.StringType),
                    th.Property(
                        "combined_listing_skus",
                        th.ArrayType(
                            th.ObjectType(
                                th.Property("sku_id", th.StringType),
                                th.Property("sku_count", th.IntegerType),
                                th.Property("product_id", th.StringType),
                                th.Property("seller_sku", th.StringType),
                            )
                        ),
                    ),
                    th.Property("display_status", th.StringType),
                    th.Property("product_name", th.StringType),
                    th.Property("seller_sku", th.StringType),
                    th.Property("sku_image", th.StringType),
                    th.Property("sku_name", th.StringType),
                    th.Property("product_id", th.StringType),
                    th.Property("sale_price", th.StringType),
                    th.Property("pfand_fee", th.StringType),
                    th.Property("platform_discount", th.StringType),
                    th.Property("seller_discount", th.StringType),
                    th.Property("sku_type", th.StringType),
                    th.Property("cancel_reason", th.StringType),
                    th.Property("original_price", th.StringType),
                    th.Property("rts_time", th.IntegerType),
                    th.Property("package_status", th.StringType),
                    th.Property("currency", th.StringType),
                    th.Property("shipping_provider_name", th.StringType),
                    th.Property("cancel_user", th.StringType),
                    th.Property("shipping_provider_id", th.StringType),
                    th.Property("is_gift", th.BooleanType),
                    th.Property(
                        "item_tax",
                        th.ArrayType(
                            th.ObjectType(
                                th.Property("tax_type", th.StringType),
                                th.Property("tax_amount", th.StringType),
                                th.Property("tax_rate", th.StringType),
                            )
                        ),
                    ),
                    th.Property("tracking_number", th.StringType),
                    th.Property("package_id", th.StringType),
                    th.Property("retail_delivery_fee", th.StringType),
                    th.Property("buyer_service_fee", th.StringType),
                    th.Property("small_order_fee", th.StringType),
                    th.Property("handling_duration_days", th.StringType),
                    th.Property("is_dangerous_good", th.BooleanType),
                    th.Property("needs_prescription", th.BooleanType),
                    th.Property("gift_retail_price", th.StringType),
                    th.Property("is_unboxing_item", th.BooleanType),
                    th.Property("unboxing_sku_code", th.StringType),
                    th.Property(
                        "unboxing_case_list",
                        th.ArrayType(
                            th.ObjectType(
                                th.Property("unbox_sku", th.StringType),
                                th.Property("unbox_sku_type", th.StringType),
                            )
                        ),
                    ),
                    th.Property("room_id", th.StringType),
                    th.Property(
                        "sub_item_info",
                        th.ArrayType(th.ObjectType()),
                    ),
                    th.Property("distance_shipping_fee", th.StringType),
                    th.Property("distance_fee", th.StringType),
                    th.Property("shipping_vat_amount", th.StringType),
                    th.Property("shipping_vat_rate", th.StringType),
                    th.Property("is_pod_customized", th.BooleanType),
                    th.Property("pod_info_id", th.StringType),
                )
            ),
        ),
        th.Property("buyer_email", th.StringType),
        th.Property("delivery_due_time", th.IntegerType),
        th.Property("is_sample_order", th.BooleanType),
        th.Property("shipping_due_time", th.IntegerType),
        th.Property("collection_due_time", th.IntegerType),
        th.Property("delivery_option_required_delivery_time", th.IntegerType),
        th.Property("is_on_hold_order", th.BooleanType),
        th.Property("delivery_time", th.IntegerType),
        th.Property("is_replacement_order", th.BooleanType),
        th.Property("is_subscription_order", th.BooleanType),
        th.Property("collection_time", th.IntegerType),
        th.Property("replaced_order_id", th.StringType),
        th.Property("is_buyer_request_cancel", th.BooleanType),
        th.Property("pick_up_cut_off_time", th.IntegerType),
        th.Property("fast_dispatch_sla_time", th.IntegerType),
        th.Property("commerce_platform", th.StringType),
        th.Property("order_type", th.StringType),
        th.Property("release_date", th.IntegerType),
        th.Property(
            "handling_duration",
            th.ObjectType(
                th.Property("days", th.StringType),
                th.Property("type", th.StringType),
            ),
        ),
        th.Property("auto_combine_group_id", th.StringType),
        th.Property("cpf_name", th.StringType),
        th.Property("is_exchange_order", th.BooleanType),
        th.Property("exchange_source_order_id", th.StringType),
        th.Property("consultation_id", th.StringType),
        th.Property("fast_delivery_program", th.StringType),
        th.Property("fulfillment_priority_level", th.IntegerType),
        th.Property("recommended_shipping_time", th.IntegerType),
        th.Property("buyer_nickname", th.StringType),
        th.Property("buyer_avatar", th.StringType),
        th.Property("order_rights", th.ArrayType(th.IntegerType)),
        th.Property(
            "shop_id",
            th.StringType,
            description="Parent shop ID from sync context",
        ),
    ).to_dict()

    @override
    def get_url_params(
        self,
        context: dict | None,
        next_page_token: Any | None,
    ) -> dict[str, Any]:
        """Return Get Order List query params."""
        params: dict[str, Any] = {
            "page_size": _PAGE_SIZE,
            "shop_cipher": (context or {}).get("shop_cipher")
            or self.config.get("shop_cipher"),
            "sort_field": "update_time",
            "sort_order": "ASC",
        }
        if next_page_token:
            params["page_token"] = next_page_token
        return params

    @override
    def get_records(self, context: dict | None):
        """Skip partitions that do not match configured shop_id, if set."""
        configured_shop_id = self.config.get("shop_id")
        if (
            configured_shop_id
            and context
            and context.get("shop_id") is not None
            and str(context.get("shop_id")) != str(configured_shop_id)
        ):
            return
        yield from super().get_records(context)


class ProductCategoriesStream(TikTokShopStream):
    """Product categories from ``GET /product/202309/categories``."""

    name = "product_categories"
    path = "/product/202309/categories"
    primary_keys = ["id"]
    replication_key = None
    records_jsonpath = "$.data.categories[*]"
    parent_stream_type = ShopStream
    ignore_parent_replication_key = True
    state_partitioning_keys = ["shop_id"]

    schema = th.PropertiesList(
        th.Property("id", th.StringType, description="Category ID"),
        th.Property(
            "parent_id",
            th.StringType,
            description="Parent category ID (0 for root categories)",
        ),
        th.Property(
            "local_name",
            th.StringType,
            description="Category name in the shop's local language",
        ),
        th.Property(
            "is_leaf",
            th.BooleanType,
            description="Whether this is a leaf category (required for product listing)",
        ),
        th.Property(
            "permission_statuses",
            th.ArrayType(th.StringType),
            description="Shop permission statuses for this category",
        ),
        th.Property(
            "shop_id",
            th.StringType,
            description="Parent shop ID from sync context",
        ),
    ).to_dict()

    @staticmethod
    def _category_version(context: dict | None, config: dict) -> str:
        if config.get("category_version"):
            return str(config["category_version"])
        region = (context or {}).get("region") or ""
        return "v2" if region.upper() in _V2_CATEGORY_REGIONS else "v1"

    @override
    def get_url_params(
        self,
        context: dict | None,
        next_page_token: Any | None,
    ) -> dict[str, Any]:
        """Return Get Categories query params."""
        return {
            "shop_cipher": (context or {}).get("shop_cipher")
            or self.config.get("shop_cipher"),
            "category_version": self._category_version(context, self.config),
        }

    @override
    def get_records(self, context: dict | None):
        """Emit leaf categories with a fresh child context (shop cipher + category).

        The SDK reuses ``child_context`` across records. Returning ``None`` from
        ``get_child_context`` for non-leaves would otherwise wipe shop context for
        subsequent leaves.
        """
        configured_shop_id = self.config.get("shop_id")
        if (
            configured_shop_id
            and context
            and context.get("shop_id") is not None
            and str(context.get("shop_id")) != str(configured_shop_id)
        ):
            return

        parent_ctx = {
            "shop_id": (context or {}).get("shop_id"),
            "shop_cipher": (context or {}).get("shop_cipher")
            or self.config.get("shop_cipher"),
            "region": (context or {}).get("region"),
        }
        for record in super().get_records(context):
            # Always yield a tuple so child_context is reset every record.
            if record.get("is_leaf"):
                yield record, {**parent_ctx, "category_id": record["id"]}
            else:
                yield record, parent_ctx

    @override
    def get_child_context(
        self,
        record: dict,
        context: dict | None,
    ) -> dict | None:
        """Pass leaf category IDs to the attributes child stream."""
        if not record.get("is_leaf"):
            return None
        return {
            "shop_id": (context or {}).get("shop_id") or record.get("shop_id"),
            "shop_cipher": (context or {}).get("shop_cipher")
            or self.config.get("shop_cipher"),
            "region": (context or {}).get("region"),
            "category_id": (context or {}).get("category_id") or record["id"],
        }


    @override
    def _sync_children(self, child_context: dict | None) -> None:
        """Skip child sync for non-leaf categories (get_child_context returns None)."""
        if not child_context:
            return
        super()._sync_children(child_context)


class AttributesStream(TikTokShopStream):
    """Category attributes from ``GET /product/202309/categories/{category_id}/attributes``."""

    name = "attributes"
    path = "/product/202309/categories/{category_id}/attributes"
    primary_keys = ["category_id", "id"]
    replication_key = None
    records_jsonpath = "$.data.attributes[*]"
    parent_stream_type = ProductCategoriesStream
    ignore_parent_replication_key = True
    state_partitioning_keys = ["shop_id", "category_id"]

    schema = th.PropertiesList(
        th.Property("id", th.StringType, description="Built-in attribute ID"),
        th.Property("name", th.StringType, description="Attribute name"),
        th.Property(
            "type",
            th.StringType,
            description="PRODUCT_PROPERTY or SALES_PROPERTY",
        ),
        # API field name is misspelled as "is_requried" in TikTok docs/responses.
        th.Property(
            "is_requried",
            th.BooleanType,
            description="Whether the attribute is always required (PRODUCT_PROPERTY)",
        ),
        th.Property(
            "values",
            th.ArrayType(
                th.ObjectType(
                    th.Property("id", th.StringType),
                    th.Property("name", th.StringType),
                    th.Property("icon_url", th.StringType),
                )
            ),
            description="Selectable values for the attribute",
        ),
        th.Property(
            "value_data_format",
            th.StringType,
            description="Data format for free-form/conditional attribute values",
        ),
        th.Property(
            "is_customizable",
            th.BooleanType,
            description="Whether sellers can customize the attribute value",
        ),
        th.Property(
            "requirement_conditions",
            th.ArrayType(
                th.ObjectType(
                    th.Property("condition_type", th.StringType),
                    th.Property("attribute_id", th.StringType),
                    th.Property("attribute_value_id", th.StringType),
                )
            ),
            description="Conditions that make the attribute required",
        ),
        th.Property(
            "is_multiple_selection",
            th.BooleanType,
            description="Whether multiple values can be selected",
        ),
        th.Property(
            "category_id",
            th.StringType,
            description="Parent category ID from sync context",
        ),
        th.Property(
            "shop_id",
            th.StringType,
            description="Parent shop ID from sync context",
        ),
    ).to_dict()

    @override
    def get_url_params(
        self,
        context: dict | None,
        next_page_token: Any | None,
    ) -> dict[str, Any]:
        """Return Get Attributes query params."""
        return {
            "shop_cipher": (context or {}).get("shop_cipher")
            or self.config.get("shop_cipher"),
            "category_version": ProductCategoriesStream._category_version(
                context,
                self.config,
            ),
        }

    @override
    def get_records(self, context: dict | None):
        """Skip partitions that do not match configured shop_id, if set."""
        configured_shop_id = self.config.get("shop_id")
        if (
            configured_shop_id
            and context
            and context.get("shop_id") is not None
            and str(context.get("shop_id")) != str(configured_shop_id)
        ):
            return
        yield from super().get_records(context)


class WarehousesStream(TikTokShopStream):
    """Warehouses from ``GET /logistics/202309/warehouses``."""

    name = "warehouses"
    path = "/logistics/202309/warehouses"
    primary_keys = ["id"]
    replication_key = None
    records_jsonpath = "$.data.warehouses[*]"
    parent_stream_type = ShopStream
    ignore_parent_replication_key = True
    state_partitioning_keys = ["shop_id"]

    schema = th.PropertiesList(
        th.Property("id", th.StringType, description="Warehouse ID"),
        th.Property(
            "entity_id",
            th.StringType,
            description="Warehouse entity ID (physical warehouse association)",
        ),
        th.Property("name", th.StringType, description="Warehouse name"),
        th.Property(
            "effect_status",
            th.StringType,
            description="ENABLED, DISABLED, or RESTRICTED",
        ),
        th.Property(
            "type",
            th.StringType,
            description="SALES_WAREHOUSE or RETURN_WAREHOUSE",
        ),
        th.Property(
            "sub_type",
            th.StringType,
            description=(
                "DOMESTIC_WAREHOUSE, CB_OVERSEA_WAREHOUSE, or "
                "CB_DIRECT_SHIPPING_WAREHOUSE"
            ),
        ),
        th.Property(
            "is_default",
            th.BooleanType,
            description="Whether this is the default warehouse",
        ),
        th.Property(
            "address",
            th.ObjectType(
                th.Property("region", th.StringType),
                th.Property("state", th.StringType),
                th.Property("city", th.StringType),
                # API field name is misspelled as "distict" in TikTok docs/responses.
                th.Property("distict", th.StringType),
                th.Property("town", th.StringType),
                th.Property("contact_person", th.StringType),
                th.Property("first_name", th.StringType),
                th.Property("last_name", th.StringType),
                th.Property("first_name_local_script", th.StringType),
                th.Property("last_name_local_script", th.StringType),
                th.Property("postal_code", th.StringType),
                th.Property("full_address", th.StringType),
                th.Property("region_code", th.StringType),
                th.Property("phone_number", th.StringType),
                th.Property("address_line1", th.StringType),
                th.Property("address_line2", th.StringType),
                th.Property("address_line3", th.StringType),
                th.Property("address_line4", th.StringType),
                th.Property(
                    "geolocation",
                    th.ObjectType(
                        th.Property("latitude", th.StringType),
                        th.Property("longitude", th.StringType),
                    ),
                ),
            ),
        ),
        th.Property(
            "shop_id",
            th.StringType,
            description="Parent shop ID from sync context",
        ),
    ).to_dict()

    @override
    def get_url_params(
        self,
        context: dict | None,
        next_page_token: Any | None,
    ) -> dict[str, Any]:
        """Return Get Warehouse List query params."""
        return {
            "shop_cipher": (context or {}).get("shop_cipher")
            or self.config.get("shop_cipher"),
        }

    @override
    def get_records(self, context: dict | None):
        """Skip partitions that do not match configured shop_id, if set."""
        configured_shop_id = self.config.get("shop_id")
        if (
            configured_shop_id
            and context
            and context.get("shop_id") is not None
            and str(context.get("shop_id")) != str(configured_shop_id)
        ):
            return
        yield from super().get_records(context)
