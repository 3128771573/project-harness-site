"""客户端信息解析：真实 IP / User-Agent / 设备标识。

原来 admin、visitlog、loginlog 各自实现了一套取 IP 与解析设备的逻辑，
统一收敛到这里，避免多处维护。
"""
from urllib.parse import urlsplit
from ipaddress import ip_address


def client_ip(request) -> str | None:
    """取真实客户端 IP。

    nginx 已配置 set_real_ip_from + real_ip_header，Cloudflare 回来的请求
    X-Forwarded-For 第一段就是访客真实 IP；直连时退回 socket 地址。
    """
    # 后端只经受控 nginx 接入：它覆盖 X-Real-IP，并在 XFF 最后追加 remote_addr。
    # 不采信可由访客伪造的 XFF 第一段；后端不得直接暴露公网。
    forwarded = request.headers.get("x-forwarded-for", "")
    candidates = [request.headers.get("x-real-ip", ""), forwarded.rsplit(",", 1)[-1].strip(), request.client.host if request.client else ""]
    for candidate in candidates:
        if not candidate or len(candidate) > 45 or "%" in candidate:
            continue
        try:
            return str(ip_address(candidate))
        except ValueError:
            continue
    return None


def parse_client(request) -> tuple[str | None, str | None]:
    """返回 (ip, user_agent)"""
    return client_ip(request), request.headers.get("user-agent")


def sanitize_referer(value: str | None) -> str | None:
    """把 referer 收敛成「协议 + 主机 + 路径」。

    原始 referer 可能带查询串（搜索词、token 片段）或超长乱码；访问记录只需要知道
    "从哪个站点的哪个页面点过来的"，所以丢掉 query/fragment/账号信息并限制长度。
    """
    if not value:
        return None
    text = value.strip()
    if not text or len(text) > 4096:
        return None
    try:
        parts = urlsplit(text)
        host = (parts.hostname or "").strip()
    except ValueError:
        return None
    if parts.scheme not in ("http", "https"):
        return None
    if not host:
        return None
    path = parts.path or "/"
    if not path.startswith("/"):
        path = "/" + path
    authority = f"[{host}]" if ":" in host else host
    return f"{parts.scheme}://{authority}{path}"[:200]


def parse_device(user_agent: str | None) -> str:
    """把 User-Agent 粗略归类成「设备 · 浏览器」"""
    if not user_agent:
        return "未知设备"
    ua = user_agent.lower()
    device = "移动端" if any(k in ua for k in ("mobile", "android", "iphone")) else "电脑"
    if "android" in ua:
        device += " Android"
    elif "iphone" in ua or "ipad" in ua or "ios" in ua:
        device += " iOS"
    elif "windows" in ua:
        device += " Windows"
    elif "mac os" in ua or "macintosh" in ua:
        device += " macOS"
    elif "linux" in ua:
        device += " Linux"
    if "edg" in ua:
        browser = "Edge"
    elif "chrome" in ua:
        browser = "Chrome"
    elif "firefox" in ua:
        browser = "Firefox"
    elif "safari" in ua:
        browser = "Safari"
    else:
        browser = "其他"
    return f"{device} · {browser}"
