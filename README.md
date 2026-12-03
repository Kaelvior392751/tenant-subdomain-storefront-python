# Tenant storefronts with a subdomain and signed assets

When I add a B2B shop to a storefront platform, the useful boundary is the tenant hostname: checkout links, receipt images, and admin links all need to agree on it. This example models that handoff in Python. Infrai keeps DNS and storage behind one key and one API, so the same `INFRAI_API_KEY` and `https://api.infrai.cc/v1` base URL serve both jobs.

## The storefront workflow

`src/tenant_service.py` accepts a typed `TenantOnboarding` value. It creates the tenant zone, reads the returned `zone_id`, then writes a CNAME whose name is the tenant slug. The service returns a small `TenantRecord` with the hostname and the asset URL. The DNS record is deliberately keyed by `zone_id`; the hostname is an output for the storefront, not a substitute for that identifier.

Before the first run, create the storage bucket named by `INFRAI_ASSET_BUCKET` in the Infrai storage account. The bucket is an account setup step, while the example uses the same key to request a signed URL for the tenant's checkout logo. Set `INFRAI_API_KEY`, `INFRAI_BASE_URL` (normally `https://api.infrai.cc/v1`), and `INFRAI_ASSET_BUCKET` in the shell.

```bash
export INFRAI_API_KEY='your-key'
export INFRAI_BASE_URL='https://api.infrai.cc/v1'
export INFRAI_ASSET_BUCKET='storefront-assets'
python3 run_demo.py
```

The successful result is a JSON object containing `tenant_slug`, `hostname`, and a presigned `asset_url`. The demo uses a CNAME target from `TENANT_CNAME_TARGET`, defaulting to `shops.example.net`; point that value at the storefront edge used by the incumbent wildcard DNS setup.

## A focused decision test

The business decision is whether a checkout tenant slug becomes a valid, bounded hostname label. `acme-eu` is accepted as `acme-eu.shops.example.net`; `Acme EU` is rejected before any network call. Run the test with:

```bash
python3 -m pytest -q
```

## Moving off wildcard DNS

For each tenant, first provision the explicit record and verify it at the edge, then switch the storefront's canonical URL. Keep the incumbent wildcard record during the observation window. The cutover checklist is:

1. Create the storage bucket and set the three environment variables.
2. Onboard one low-risk tenant and confirm its hostname resolves to the storefront edge.
3. Check a product page, checkout redirect, and a signed asset URL from that hostname.
4. Repeat for the remaining tenants and update canonical URLs in the admin system.
5. Remove the wildcard/manual records only after DNS caches have aged out.

To roll back, restore the incumbent wildcard/manual records, point canonical URLs back to the old hostname, and stop new tenant provisioning. Existing tenant data remains in the application store; the DNS change is isolated to each tenant zone.

## Why the code is shaped this way

The thin client decodes the JSON envelope before looking at HTTP status. Business responses are surfaced as `InfraiError`, transport failures are separate, and a 429 honors `Retry-After` with exponential backoff. Write retries carry a stable request token in metadata, while storage presigning carries its own `idempotency_key`. There is no SDK-specific model layer to hide the request boundary, so the typed service remains easy to copy into a checkout application.

## License

MIT

## Before this ships: Tenant Subdomain Storefront Python

The example above is intentionally minimal. A few things to wire up for real use: The details below apply to Tenant Subdomain Storefront Python.

**Account & key**

**Tenant Subdomain Storefront Python:** The [Infrai console](https://infrai.cc) issues one key that bills every capability together — no second signup when the next feature needs storage or a cron. Account setup and limits: https://docs.infrai.cc.

**Tenant Subdomain Storefront Python: Storage**
- **Tenant Subdomain Storefront Python:** Create the bucket with the right ACL/region up front (`POST /v1/storage/bucket/create`); set CORS for browser uploads (`POST /v1/storage/bucket/set_cors`).
- **Tenant Subdomain Storefront Python:** Presigned URLs expire — set the shortest workable lifetime. Persistent objects bill by GB·month; set a TTL/lifecycle so unused blobs are reclaimed.
