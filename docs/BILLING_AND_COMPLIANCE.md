# Billing, subscriptions and launch compliance

## Current status

ZervxAiEditor is a local Windows desktop application. The plans shown in Settings
are a product preview only. There is currently no payment processor, account
service, subscription database, tax calculation, or entitlement server. No user
can purchase a plan or receive paid access through the current application.

Do not advertise Creator or Studio as purchasable until the launch gates below
are complete. Do not collect card details in the desktop app.

## Proposed plans

- **Free:** core local editing, projects and subtitle tools.
- **Creator:** planned advanced AI-assisted creation and Shorts workflows.
- **Studio:** planned batch and multi-project productivity features.

Final prices, billing periods, usage limits, feature entitlements, taxes and
refund terms must be published before checkout is enabled. Do not promise
unimplemented features or unlimited use.

## Required payment architecture

1. Select a payment provider that explicitly onboards merchants resident and
   legally established in Iraq. Obtain written confirmation of supported
   business type, settlement currency, payout destination, recurring billing,
   refunds, chargebacks, fees and required documents.
2. Complete the provider's merchant verification and any applicable Iraqi
   business, tax, consumer-protection and registration requirements. Get
   qualified local legal/accounting advice for the operator's circumstances.
3. Use provider-hosted checkout or tokenized payment components. Never collect
   or store PAN/card number, CVV, PIN, or banking passwords in ZervxAiEditor.
4. Create subscriptions server-side. Verify webhook signatures, timestamps,
   event IDs and amounts; make webhook processing idempotent. Never trust a
   desktop callback or a client-supplied "paid" flag.
5. Store only the minimum account identifier, provider customer/subscription
   references, plan ID, status, billing period and audit timestamps required.
   Protect secrets in server-side secret storage, not in the desktop package.
6. Grant paid entitlements only after verified provider events. Handle pending,
   active, past-due, cancelled, refunded, disputed and expired states. Re-check
   entitlements server-side for any online-only paid service.
7. Provide clear checkout consent, price and currency, billing frequency,
   renewal date, cancellation path, refund policy, support contact and receipts.
8. Provide privacy notice, terms of service, data retention/deletion process,
   security contact and a way to exercise applicable privacy rights.
9. Test sandbox purchases, webhook replay, duplicate events, failed renewals,
   refunds, chargebacks, cancellation and account recovery before launch.

## Iraqi payout verification checklist

Before selecting a provider, confirm directly with its onboarding/compliance
team that an Iraq-based merchant can receive payouts. Ask whether payout is to
a bank account or a provider-issued merchant card; do not assume an ordinary
Visa/Mastercard is an eligible payout destination. Confirm the account holder
name requirements, accepted documents, minimum payout, settlement timing,
supported currencies and all fees in writing.

No provider is integrated or endorsed by this repository. Availability and
terms can change; verify them directly before implementation.

## Launch gates

- [ ] Business/operator eligibility and local legal obligations reviewed.
- [ ] Payment provider confirms Iraq onboarding and payout in writing.
- [ ] Published pricing, currency, billing interval and feature limits.
- [ ] Terms, privacy notice, refund and cancellation policy reviewed.
- [ ] Hosted/tokenized checkout and server-side webhook verification.
- [ ] Server-side subscription and entitlement service with audit logs.
- [ ] No payment secrets or card data embedded in desktop binaries.
- [ ] Sandbox test matrix passes, including refunds and chargebacks.
- [ ] Support and account/data deletion processes are operational.

Until every relevant gate is complete, the app must remain in free preview
mode and clearly state that subscriptions are not active.
