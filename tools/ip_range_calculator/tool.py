import ipaddress

from core.errors import Problem

title = "IP range calculator"
about = "The smallest range that has all the IPs in a list."
where = "Global"


def run(args):
    try:
        ips = [ipaddress.ip_address(ip) for ip in args.get("ips", "").replace(",", " ").split()]
    except ValueError as e:
        raise Problem(str(e) + ".")
    if not ips:
        raise Problem("Please enter some IPs.")
    if len({ip.version for ip in ips}) > 1:
        raise Problem("IPv4 and IPv6 can't be in the same range.")
    kind = args.get("type")
    if kind and kind != str(ips[0].version):
        raise Problem(f"These are IPv{ips[0].version} IPs. Please change the type.")
    net = ipaddress.ip_network(ips[0])
    while not all(ip in net for ip in ips):
        net = net.supernet()
    # wikimedia wikis don't block bigger ones
    return {"range": str(net), "too_big": net.prefixlen < (16 if net.version == 4 else 19)}
