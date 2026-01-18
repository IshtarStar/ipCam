from dataclasses import dataclass, field
from typing import Optional, Set

@dataclass
class Device:
    ip: str
    hostname: Optional[str] = None
    open_ports: Set[int] = field(default_factory=set)

    @property
    def has_rtsp(self) -> bool:
        return 554 in self.open_ports

    @property
    def has_http(self) -> bool:
        return 80 in self.open_ports or 443 in self.open_ports
