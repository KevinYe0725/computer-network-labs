import argparse
from functools import partial
from http import HTTPStatus
import mimetypes
from pathlib import Path
import socket
from threading import Thread
from urllib.parse import unquote, urlsplit


HEADER_END = b"\r\n\r\n"
MAX_REQUEST_HEADER = 64 * 1024


class RequestError(Exception):
    def __init__(self, status):
        self.status = status
        super().__init__(HTTPStatus(status).phrase)


def read_request(client):
    """TCP 是字节流，读到空行才收到完整的 HTTP 请求首部。"""
    data = bytearray()
    while (header_end := data.find(HEADER_END)) < 0:
        try:
            chunk = client.recv(4096)
        except socket.timeout as exc:
            raise RequestError(408) from exc
        if not chunk:
            if data:
                raise RequestError(400)
            return None
        data.extend(chunk)
        if len(data) >= MAX_REQUEST_HEADER and HEADER_END not in data:
            raise RequestError(431)
    if header_end + len(HEADER_END) > MAX_REQUEST_HEADER:
        raise RequestError(431)

    try:
        method, target, version = data.split(b"\r\n", 1)[0].decode("ascii").split(" ")
    except (UnicodeDecodeError, ValueError) as exc:
        raise RequestError(400) from exc
    if version not in ("HTTP/1.0", "HTTP/1.1") or not target:
        raise RequestError(400)
    if any(ord(char) < 33 or ord(char) == 127 for char in target):
        raise RequestError(400)
    if method != "GET":
        raise RequestError(405)
    return target


def http_response(status, body, headers=(), reason=None):
    if reason is None:
        reason = HTTPStatus(status).phrase
    lines = [f"HTTP/1.1 {status} {reason}"]
    lines.extend(f"{name}: {value}" for name, value in headers)
    if status >= 200 and status not in (204, 304):
        lines.append(f"Content-Length: {len(body)}")
    lines.append("Connection: close")
    return "\r\n".join(lines).encode("iso-8859-1") + HEADER_END + body


def error_response(status):
    title = f"{status} {HTTPStatus(status).phrase}"
    body = f"<!doctype html><meta charset=utf-8><title>{title}</title><h1>{title}</h1>".encode()
    headers = [("Content-Type", "text/html; charset=utf-8")]
    if status == 405:
        headers.append(("Allow", "GET"))
    return http_response(status, body, headers)


def static_file(root, target):
    try:
        parsed = urlsplit(target)
        decoded = unquote(parsed.path, errors="strict")
    except ValueError as exc:
        raise RequestError(400) from exc
    if parsed.scheme or parsed.netloc or not decoded.startswith("/") or "\0" in decoded:
        raise RequestError(400)

    relative = decoded.lstrip("/") or "HelloWorld.html"
    candidate = Path(relative)
    if not candidate.name or any(part.startswith(".") for part in candidate.parts):
        raise RequestError(404)
    file_path = (root / candidate).resolve()
    if not file_path.is_relative_to(root):
        raise RequestError(404)
    if not file_path.is_file() and not candidate.suffix:
        file_path = (root / candidate.with_suffix(".html")).resolve()
    if not file_path.is_relative_to(root) or not file_path.is_file():
        raise RequestError(404)
    return file_path


def handle_web(client, root):
    target = read_request(client)
    if target is None:
        return
    file_path = static_file(root, target)
    try:
        body = file_path.read_bytes()
    except FileNotFoundError as exc:
        raise RequestError(404) from exc
    except OSError as exc:
        raise RequestError(500) from exc
    content_type = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
    if content_type.startswith("text/"):
        content_type += "; charset=utf-8"
    client.sendall(http_response(200, body, [("Content-Type", content_type)]))
    print(f"200 {target}", flush=True)


def serve_connection(client, handler):
    with client:
        client.settimeout(10)
        try:
            try:
                handler(client)
            except RequestError as exc:
                client.sendall(error_response(exc.status))
                print(f"{exc.status} {exc}", flush=True)
        except OSError as exc:
            print(f"连接结束 {exc}", flush=True)


def serve(host, port, handler, *, threaded=False):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind((host, port))
        server.listen(64)
        print(f"Listening on http://{host}:{server.getsockname()[1]}", flush=True)
        while True:
            client, _ = server.accept()
            if threaded:
                Thread(target=serve_connection, args=(client, handler), daemon=True).start()
            else:
                serve_connection(client, handler)


def main():
    parser = argparse.ArgumentParser(description="实验 5.1 TCP 静态 Web 服务器")
    parser.add_argument("port", type=int, nargs="?", default=6789)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    try:
        serve(args.host, args.port, partial(handle_web, root=args.root.resolve()))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
