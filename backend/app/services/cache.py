"""进程内 TTL 缓存。

站点是单进程 uvicorn（2C2G 服务器只起 1 个 worker），用进程内缓存即可，
避免为聚合统计反复扫表。多进程部署时需要换成 Redis，这里不做过度设计。
"""
import time

_store: dict[str, tuple[float, object]] = {}


def get(key: str, ttl: float):
    """取缓存；过期返回 None"""
    item = _store.get(key)
    if item is None:
        return None
    stamp, value = item
    if time.monotonic() - stamp > ttl:
        _store.pop(key, None)
        return None
    return value


def put(key: str, value) -> None:
    _store[key] = (time.monotonic(), value)


def drop(prefix: str = "") -> None:
    """删除缓存（按前缀）"""
    for key in [k for k in _store if k.startswith(prefix)]:
        _store.pop(key, None)
