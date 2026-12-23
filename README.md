# tap-tiktok-shop

A [Singer](https://www.singer.io/) tap that extracts data from **TikTokShop**. It is built with [hotglue-singer-sdk](https://github.com/hotgluexyz/HotglueSingerSDK) and speaks the standard Singer message protocol on stdout, so you can pair it with any compatible target.

## Features

- **REST**-style HTTP streams (see `client.py` / `streams.py`).
- HMAC-SHA256 **request signing** (`app_key`, `timestamp`, `sign` query params) plus `x-tts-access-token` header.
- **OAuth refresh** via `POST https://auth.tiktok-shops.com/api/token/refreshToken`.
- Configurable **`api_url`** and optional **`start_date`** (see [Configuration](#configuration)).

### Streams

| Stream | Endpoint / notes | Primary key | Replication key |
| ------ | ---------------- | ----------- | ----------------- |
| `shop` | `GET /authorization/202309/shops` (authorized shops; single page) | `id` | full table |
| `products` | `POST /product/202502/products/search` (child of `shop`; page_token pagination) | `id` | `update_time` |
| `orders` | `POST /order/202309/orders/search` (child of `shop`; page_token pagination) | `id` | `update_time` |
| `product_categories` | `GET /product/202309/categories` (child of `shop`; full table) | `id` | full table |
| `warehouses` | `GET /logistics/202309/warehouses` (child of `shop`; full table) | `id` | full table |

## Requirements

- Python **3.10+** (see `requires-python` in `pyproject.toml`).

## Installation

1. **Clone** this repository and `cd` into the project directory.
2. **Create `config.json`** in the project root with your credentials and settings (see [Configuration](#configuration) for the fields and an example).
3. **Create a virtual environment** and activate it:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

On Windows, use `.venv\Scripts\activate` instead of `source .venv/bin/activate`.

4. **Install the package** in editable mode:

```bash
pip install -e .
```

5. **Run the tap** (with the venv still activated):

```bash
tap-tiktok-shop --help
```

## Configuration

| Setting | Type | Required | Default | Description |
| ------- | ---- | -------- | ------- | ----------- |
| `client_id` | string | yes* | — | TikTok Shop App Key. |
| `client_secret` | string | yes* | — | TikTok Shop App Secret (signs requests). Sensitive. |
| `app_key` | string | no | — | Legacy name for `client_id`. |
| `app_secret` | string | no | — | Legacy name for `client_secret`. Sensitive. |
| `refresh_token` | string | yes | — | OAuth refresh token. Sensitive. |
| `access_token` | string | no | — | Seller access token (`x-tts-access-token`); refreshed when expired. Sensitive. |
| `expires_in` | integer | no | — | Unix timestamp when the current access token expires. |
| `shop_id` | string | no | — | TikTok Shop ID (limits child streams to this shop when set). |
| `shop_cipher` | string | no | — | Optional shop cipher override; normally from the `shop` stream. |
| `category_version` | string | no | inferred | Category tree version for `product_categories` (`v1`/`v2`); defaults from shop region. |
| `start_date` | string (datetime) | no | `2000-01-01T00:00:00Z` | Earliest record date to sync. |
| `api_url` | string | no | `https://open-api.tiktokglobalshop.com` | Base URL for the API. |

\* Existing configs can use `app_key` and `app_secret` instead. When both pairs are set, `client_id` and `client_secret` are used.

Run `tap-tiktok-shop --about` (or `tap-tiktok-shop --about --format=markdown`) for the authoritative schema for your installed version.

### Example `config.json`

```json
{
  "client_id": "YOUR_APP_KEY",
  "client_secret": "YOUR_APP_SECRET",
  "refresh_token": "YOUR_REFRESH_TOKEN",
  "access_token": "YOUR_ACCESS_TOKEN",
  "shop_id": "",
  "start_date": "2000-01-01T00:00:00Z",
  "api_url": "https://open-api.tiktokglobalshop.com"
}
```

Do not commit real credentials. Prefer environment variables or a secrets manager in production.

### Environment-based config

You can load settings from the process environment using `--config=ENV` (the SDK merges env into config). Env names follow the tap’s setting keys (see `tap-tiktok-shop --about`).

## Usage

With your virtual environment **activated** and `config.json` in place:

Discover stream catalog:

```bash
tap-tiktok-shop --config config.json --discover > catalog.json
```

Run a sync (with optional state):

```bash
tap-tiktok-shop --config config.json --catalog catalog.json --state state.json
```

Pipe to any Singer target:

```bash
tap-tiktok-shop --config config.json --catalog catalog.json | target-jsonl
```

Inspect built-in settings and stream metadata:

```bash
tap-tiktok-shop --about
```

## API / documentation

TODO: Add your vendor’s base URLs, auth docs, and links (compare to the “API hosts” section in a finished tap README).


## License
MIT — see `LICENSE` and `pyproject.toml`.
