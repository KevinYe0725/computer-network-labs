import argparse
from functools import partial
from hashlib import sha256
from http.client import HTTPException, HTTPResponse
from pathlib import Path
import socket
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit

from WebServer import HEADER_END, RequestError, http_response, read_request, serve


HOP_BY_HOP = {
    "connection", "keep-alive", "proxy-authenticate", "proxy-authorization",
    "proxy-connection", "te", "trailer", "transfer-encoding", "upgrade",
}


def parse_destination(target):
    # 支持浏览器访问代理地址和配置 HTTP 正向代理两种方式。
    url = f"http://{target[1:]}" if target.startswith("/") else target
    try:
        parsed = urlsplit(url)
        host = parsed.hostname
        port = parsed.port
    except ValueError as exc:
        raise RequestError(400) from exc
    if parsed.scheme != "http" or not host or port == 0 or "@" in parsed.netloc or parsed.fragment:
        raise RequestError(400)

    if port is None:
        port = 80
    authority = f"[{host}]" if ":" in host else host
    if port != 80:
        authority = f"{authority}:{port}"
    path = parsed.path or "/"
    if parsed.query:
        path += f"?{parsed.query}"
    return host, port, authority, path


def fetch_response(host, port, authority, path):
    request = (
        f"GET {path} HTTP/1.1\r\nHost: {authority}\r\n"
        "Accept-Encoding: identity\r\nConnection: close\r\n\r\n"
    ).encode("ascii")
    try:
        with socket.create_connection((host, port), timeout=8) as origin:
            origin.sendall(request)
            with HTTPResponse(origin, method="GET") as response:
                response.begin()
                # HTTPResponse 根据长度或分块格式读取完整正文，二进制数据原样保留。
                body = response.read()
                connection_fields = {
                    name.strip().lower()
                    for value in response.headers.get_all("Connection", [])
                    for name in value.split(",")
                }
                blocked = HOP_BY_HOP | connection_fields | {"content-length", "set-cookie", "x-cache"}
                headers = [(name, value) for name, value in response.getheaders()
                           if name.lower() not in blocked and "\n" not in value and "\r" not in value]
                directives = {
                    item.split("=", 1)[0].strip().lower()
                    for value in response.headers.get_all("Cache-Control", [])
                    for item in value.split(",")
                }
                cacheable = response.status == 200 and not directives.intersection(
                    {"private", "no-store", "no-cache"}
                ) and response.getheader("Vary", "").strip() != "*"
                return http_response(response.status, body, headers, response.reason), cacheable
    except socket.gaierror as exc:
        missing_name = {socket.EAI_NONAME, getattr(socket, "EAI_NODATA", socket.EAI_NONAME)}
        raise RequestError(404 if exc.errno in missing_name else 502) from exc
    except socket.timeout as exc:
        raise RequestError(504) from exc
    except (OSError, HTTPException) as exc:
        raise RequestError(502) from exc


def write_cache(cache_file, payload):
    # 同目录的临时文件写完后原子替换，其他线程始终读到完整的响应。
    temp = NamedTemporaryFile(dir=cache_file.parent, prefix=".response-", delete=False)
    temp_path = Path(temp.name)
    try:
        with temp:
            temp.write(payload)
        temp_path.replace(cache_file)
    finally:
        temp_path.unlink(missing_ok=True)


def handle_proxy(client, cache_dir):
    target = read_request(client)
    if target is None:
        return
    if target == "/favicon.ico":
        raise RequestError(404)
    host, port, authority, path = parse_destination(target)
    url = f"http://{authority}{path}"
    cache_file = cache_dir / (sha256(url.encode("ascii")).hexdigest() + ".http")

    try:
        payload = cache_file.read_bytes()
        cache_result = "HIT"
    except OSError:
        payload, cacheable = fetch_response(host, port, authority, path)
        cache_result = "MISS"
        if cacheable:
            try:
                write_cache(cache_file, payload)
            except OSError as exc:
                print(f"缓存写入失败 {exc}", flush=True)
    cache_header = f"\r\nX-Cache: {cache_result}\r\n\r\n".encode("ascii")
    client.sendall(payload.replace(HEADER_END, cache_header, 1))
    status = payload.split(b" ", 2)[1].decode("ascii")
    print(f"{cache_result} {status} {url}", flush=True)


def main():
    parser = argparse.ArgumentParser(description="实验 5.2 多线程 HTTP 缓存代理")
    parser.add_argument("port", type=int, nargs="?", default=8888)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--cache-dir", type=Path, default=Path(__file__).resolve().parent / ".proxy-cache")
    args = parser.parse_args()
    args.cache_dir.mkdir(parents=True, exist_ok=True)
    try:
        serve(args.host, args.port, partial(handle_proxy, cache_dir=args.cache_dir), threaded=True)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
