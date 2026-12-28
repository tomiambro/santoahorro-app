import ipaddress

from django.conf import settings
from django.http import HttpRequest

IPNetwork = ipaddress.IPv4Network | ipaddress.IPv6Network


def _parse_trusted_networks() -> tuple[IPNetwork, ...]:
    networks: list[IPNetwork] = []
    for raw in getattr(settings, "TRUSTED_PROXY_NETWORKS", ()):
        try:
            networks.append(ipaddress.ip_network(raw, strict=False))
        except ValueError:
            continue
    return tuple(networks)


def _is_trusted_proxy(remote_addr: str, trusted_networks: tuple[IPNetwork, ...]) -> bool:
    try:
        ip_obj = ipaddress.ip_address(remote_addr)
    except ValueError:
        return False
    return any(ip_obj in net for net in trusted_networks)


def get_client_ip(request: HttpRequest) -> str:
    """Return client IP, trusting forwarded headers only from configured local proxy CIDRs."""
    remote_addr = (request.META.get("REMOTE_ADDR") or "").strip()
    trusted_networks = _parse_trusted_networks()

    if remote_addr and _is_trusted_proxy(remote_addr, trusted_networks):
        cf_ip = (request.META.get("HTTP_CF_CONNECTING_IP") or "").strip()
        if cf_ip:
            try:
                ipaddress.ip_address(cf_ip)
                return cf_ip
            except ValueError:
                pass

        xff = request.META.get("HTTP_X_FORWARDED_FOR") or ""
        if xff:
            hops = [part.strip() for part in xff.split(",") if part.strip()]
            for hop in reversed(hops):
                try:
                    ipaddress.ip_address(hop)
                except ValueError:
                    continue
                if not _is_trusted_proxy(hop, trusted_networks):
                    return hop
            if hops:
                return hops[0]

    return remote_addr
