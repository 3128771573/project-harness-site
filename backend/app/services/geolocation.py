"""离线 ip2region 查询；文件模式、小型有界缓存，无 HTTP 查询或 GPS 采集。"""
from functools import lru_cache
from ipaddress import ip_address
from pathlib import Path
import logging

DATA = Path(__file__).resolve().parent.parent / "data"
logger = logging.getLogger("harness.geo")


@lru_cache(maxsize=2048)
def lookup(ip: str | None) -> dict:
    unknown = {"label": "地区未知", "country": "", "province": "", "city": "", "isp": "", "source": "unavailable"}
    try:
        address = ip_address(ip or "")
    except ValueError:
        return unknown
    if not address.is_global:
        return {**unknown, "label": "内网或保留地址", "source": "reserved"}
    path = DATA / f"ip2region_v{address.version}.xdb"
    searcher = None
    try:
        from ip2region import searcher as xdb, util
        searcher = xdb.new_with_file_only(util.IPv4 if address.version == 4 else util.IPv6, str(path))
        parts = (searcher.search(str(address)) or "").split("|")
        if len(parts) != 5:
            return unknown
        country, province, city, isp, iso = ["" if x in ("0", "-", "null") else x.strip() for x in parts]
        label = " · ".join(dict.fromkeys(x for x in (country, province, city) if x)) or "地区未知"
        return {"label": label, "country": country, "province": province, "city": city, "isp": isp,
                "country_code": iso, "source": "ip2region", "approximate": True}
    except (OSError, ValueError, ImportError):
        logger.warning("离线 IP 数据不可用（IPv%s）", address.version)
        return unknown
    finally:
        if searcher is not None:
            searcher.close()


def status():
    return {"provider": "ip2region", "offline": True,
            "ipv4_ready": (DATA / "ip2region_v4.xdb").is_file(),
            "ipv6_ready": (DATA / "ip2region_v6.xdb").is_file()}
