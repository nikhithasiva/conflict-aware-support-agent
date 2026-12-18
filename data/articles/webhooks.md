---
id: webhooks
title: Webhooks
category: integrations
updated: 2025-03-18
---

## Adding an endpoint

Open Settings > Developers > Webhooks and select Add endpoint. The address must start with https, because we do not deliver to unencrypted URLs. After you save, we send a test event so you can confirm that your server receives it and answers with a success code.

## Events you can receive

You can subscribe to invoice.sent, invoice.paid, and invoice.overdue events. Each event carries the invoice number and the amount, and nothing else that identifies your customer. Choose only the events you need, because every extra event is one more message your server has to handle.

## Failed deliveries

If your server does not answer with a success code, we try again. Failed deliveries are retried up to 5 times over 24 hours. After the last attempt the event is dropped, and the endpoint is flagged in the list so you can see that something needs attention.
