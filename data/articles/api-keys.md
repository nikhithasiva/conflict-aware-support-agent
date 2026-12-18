---
id: api-keys
title: API keys
category: integrations
updated: 2024-06-18
---

## Creating a key

Open Settings > Developers > API keys and select Create key. Give the key a name that describes what it is used for. The full key is shown only once, so copy it into your password manager straight away. If you lose it, you need to create a new key.

## Request limits

The API accepts up to 60 requests per minute per key. Requests over the limit receive an error response and are not processed. Spread your calls out evenly instead of sending them in bursts, which makes it easier to stay within the limit.

## Revoking keys

Select Revoke next to a key to stop it working immediately. Revoke any key that has been shared by mistake, posted in public, or used by someone who has left your team. Revoked keys cannot be restored, and any program still using the key will start receiving errors.
