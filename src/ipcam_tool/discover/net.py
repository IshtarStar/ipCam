import ipaddress
import socket

def guess_local_ipv4() -> str:
    # Verwendet "UDP connect trick" (kein Traffic) um die bevorzugte lokale IP zu finden.
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    finally:
        s.close()

def default_network_cidr(ip: str, prefix: int = 24) -> str:
    net = ipaddress.ip_network(f"{ip}/{prefix}", strict=False)
    return str(net)
