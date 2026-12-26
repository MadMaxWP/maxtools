import ipaddress

import requests

import settings
from core import wiki
from core.errors import Problem

title = "Proxy checker"
about = "Is an IP a proxy or VPN, where is it from and is it globally blocked."
where = "Global"
fields = ("ip",)
keep = 600


def run(args):
    try:
        ip = str(ipaddress.ip_address(args.get("ip", "").strip()))
    except ValueError:
        raise Problem("Please enter an IP.")
    r = requests.get(
        "https://proxycheck.io/v2/" + ip, params={"vpn": 1, "asn": 1, "key": settings.proxycheck_key},
        headers={"User-Agent": settings.user_agent}, timeout=15,
    )
    r.raise_for_status()
    data = r.json()
    found = next((v for v in data.values() if isinstance(v, dict)), None)
    if not found:
        raise Problem(data.get("message", "proxycheck.io did not answer."), 502)
    blocks = wiki.api(wiki.meta, list="globalblocks", bgip=ip)["query"]["globalblocks"]
    keys = ("proxy", "type", "provider", "organisation", "asn", "range", "country", "region", "city", "timezone")
    return {"ip": ip, **{k: found.get(k) or "" for k in keys}, "blocks": blocks}
