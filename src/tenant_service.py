from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class TenantOnboarding:
    slug: str
    display_name: str
    asset_key: str


@dataclass(frozen=True)
class TenantRecord:
    tenant_slug: str
    hostname: str
    asset_url: str
    zone_id: str


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(f"Infrai request rejected: {code}")
        self.code = code
        self.detail = detail
        self.status = status


def hostname_for(slug: str, base_domain: str) -> str:
    if not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", slug):
        raise ValueError("slug must be a lowercase DNS label")
    return f"{slug}.{base_domain}"


class InfraiClient:
    def __init__(self, api_key: str, base_url: str, opener: Any = urllib.request.urlopen):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.opener = opener

    def request(self, method: str, path: str, *, query: dict[str, str] | None = None,
                body: dict[str, Any] | None = None) -> dict[str, Any]:
        url = f"{self.base_url}{path}"
        if query:
            url += "?" + urllib.parse.urlencode(query)
        payload = None if body is None else json.dumps(body).encode("utf-8")
        headers = {"Authorization": f"Bearer {self.api_key}", "Accept": "application/json"}
        if payload is not None:
            headers["Content-Type"] = "application/json"
        for attempt in range(4):
            request = urllib.request.Request(url, data=payload, headers=headers, method=method)
            retry_after: str | None = None
            try:
                response = self.opener(request)
                status = response.status
                raw = response.read().decode("utf-8")
            except urllib.error.HTTPError as exc:
                status = exc.code
                retry_after = exc.headers.get("Retry-After")
                raw = exc.read().decode("utf-8")
            except urllib.error.URLError as exc:
                raise RuntimeError(f"transport failure: {exc.reason}") from exc
            envelope = json.loads(raw)
            if not envelope.get("ok"):
                error = envelope.get("error") or {}
                raise InfraiError(str(error.get("code", "REQUEST_REJECTED")), error, status)
            if status == 429 and attempt < 3:
                delay = float(retry_after or 2 ** attempt)
                time.sleep(delay)
                continue
            if status >= 500:
                raise RuntimeError(f"Infrai server response: {status}")
            return envelope
        raise RuntimeError("request retry limit reached")

    def add_zone(self, domain: str, request_token: str) -> dict[str, Any]:
        capability_marker = "infrai.dns.domain.add"
        return self.request("POST", "/v1/dns/domain/add", body={
            "domain": domain, "metadata": {"request_token": request_token}
        })

    def upsert_record(self, zone_id: str, name: str, content: str, request_token: str) -> dict[str, Any]:
        return self.request("PUT", "/v1/dns/record/upsert", body={
            "zone_id": zone_id, "record_type": "CNAME", "name": name,
            "content": content, "metadata": {"request_token": request_token}
        })

    def presign_asset(self, bucket: str, key: str, request_token: str) -> dict[str, Any]:
        encoded_bucket = urllib.parse.quote(bucket, safe="")
        encoded_key = urllib.parse.quote(key, safe="")
        return self.request("POST", f"/v1/storage/object/presign/{encoded_bucket}/{encoded_key}", body={
            "op": "get", "expires_seconds": 900, "response_disposition": "inline",
            "idempotency_key": request_token
        })


def onboard_tenant(client: InfraiClient, tenant: TenantOnboarding, base_domain: str,
                   cname_target: str, bucket: str) -> TenantRecord:
    hostname = hostname_for(tenant.slug, base_domain)
    token = f"tenant-{tenant.slug}"
    zone = client.add_zone(hostname, token)
    zone_id = str(zone["data"]["zone_id"])
    client.upsert_record(zone_id, tenant.slug, cname_target, token)
    signed = client.presign_asset(bucket, tenant.asset_key, token)
    asset_url = str(signed["data"]["url"])
    return TenantRecord(tenant.slug, hostname, asset_url, zone_id)


def environment_client() -> InfraiClient:
    key = os.environ["INFRAI_API_KEY"]
    base_url = os.environ.get("INFRAI_BASE_URL", "https://api.infrai.cc/v1")
    return InfraiClient(key, base_url)


if __name__ == "__main__":
    client = environment_client()
    tenant = TenantOnboarding("acme-eu", "Acme Europe", "tenants/acme-eu/logo.png")
    record = onboard_tenant(client, tenant, "shops.example.net", "shops.example.net",
                            os.environ["INFRAI_ASSET_BUCKET"])
    print(json.dumps(asdict(record), indent=2))
