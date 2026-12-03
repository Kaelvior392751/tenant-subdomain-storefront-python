import pytest

from src.tenant_service import hostname_for


def test_checkout_slug_becomes_a_lowercase_tenant_hostname() -> None:
    assert hostname_for("acme-eu", "shops.example.net") == "acme-eu.shops.example.net"


def test_checkout_display_name_is_not_used_as_a_dns_label() -> None:
    with pytest.raises(ValueError):
        hostname_for("Acme EU", "shops.example.net")
