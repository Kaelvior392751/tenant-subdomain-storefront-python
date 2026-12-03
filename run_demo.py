import json
import os

from src.tenant_service import TenantOnboarding, asdict, environment_client, onboard_tenant


def main() -> None:
    record = onboard_tenant(
        environment_client(),
        TenantOnboarding("acme-eu", "Acme Europe", "tenants/acme-eu/logo.png"),
        os.environ.get("TENANT_BASE_DOMAIN", "shops.example.net"),
        os.environ.get("TENANT_CNAME_TARGET", "shops.example.net"),
        os.environ["INFRAI_ASSET_BUCKET"],
    )
    print(json.dumps(asdict(record), indent=2))


if __name__ == "__main__":
    main()
