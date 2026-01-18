import asyncio
from typing import Iterable, Dict, List, Set

COMMON_CAM_PORTS = [80, 443, 554, 8000, 8080, 8899, 37777]

async def _probe_port(ip: str, port: int, timeout: float) -> bool:
    try:
        conn = asyncio.open_connection(ip, port)
        reader, writer = await asyncio.wait_for(conn, timeout=timeout)
        writer.close()
        try:
            await writer.wait_closed()
        except Exception:
            pass
        return True
    except Exception:
        return False

async def probe_host_ports(ip: str, ports: Iterable[int], timeout: float = 0.35) -> Set[int]:
    tasks = [asyncio.create_task(_probe_port(ip, p, timeout)) for p in ports]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    open_ports = set()
    for p, ok in zip(ports, results):
        if ok is True:
            open_ports.add(p)
    return open_ports

async def scan_network(cidr: str, ports: List[int] = None, concurrency: int = 256) -> Dict[str, Set[int]]:
    """
    Returns: { ip -> set(open_ports) } only for hosts with at least one open port.
    """
    import ipaddress
    ports = ports or COMMON_CAM_PORTS
    net = ipaddress.ip_network(cidr, strict=False)

    sem = asyncio.Semaphore(concurrency)
    found: Dict[str, Set[int]] = {}

    async def scan_one(ip: str):
        async with sem:
            open_ports = await probe_host_ports(ip, ports)
            if open_ports:
                found[ip] = open_ports

    tasks = [asyncio.create_task(scan_one(str(ip))) for ip in net.hosts()]
    await asyncio.gather(*tasks)
    return found
