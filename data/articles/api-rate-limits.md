---
id: api-rate-limits
title: API rate limits
category: integrations
updated: 2025-11-20
---

## Request limits

Each API key can make up to 100 requests per minute. When you go over the limit, the API answers with a 429 status code and does not process the request. The limit applies per key, so separate keys for separate programs do not slow each other down.

## Backing off

A 429 response includes a Retry-After header that tells you how many seconds to wait. Wait at least that long before trying again, and double the delay if you get another 429. Programs that keep retrying immediately can be blocked for several minutes.

## Working in bulk

If you need to create many invoices, use the batch endpoint. One batch call accepts up to 50 invoices, which uses one request instead of fifty. Batch calls are reported in the response one invoice at a time, so a single bad invoice does not stop the others from being created.
