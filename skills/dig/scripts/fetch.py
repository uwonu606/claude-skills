#!/usr/bin/env python3
"""URL 여러 개를 받아, 받은 그대로의 파일과 본문 텍스트 파일로 둔다. 받은 것은 저장만 하고 실행하지 않는다.

  fetch.py --into <폴더> [--resting <파일>] [--user-agent <UA>] <url> [<url> ...]

실행할 때마다 <폴더> 아래에 새 빈 폴더를 만들고 그 안에만 쓴다. 파일 이름은 번호와 host 로만 짓는다.
  <번호>-<host>.<확장자>   받은 그대로의 바이트
  <번호>-<host>.txt        본문 텍스트(UTF-8). HTML 은 태그와 script·style 을 뺀 글이고, JSON·XML·text 는 글자 그대로다.
                           PDF·이미지처럼 글이 아닌 것에는 없다
  index.tsv                URL 마다 한 줄: 번호, 상태, HTTP 코드, 본문 글자 수, 준 URL, 최종 URL, 받은 파일, 본문 파일
http·https 만 받고, redirect 도 http·https 로만 따라간다. 보내는 header 는 User-Agent 와 Accept 뿐이다.
같은 host 를 다시 부를 때는 사이를 띄운다. 429 를 준 host 는 남은 URL 을 부르지 않고 `쉼(429)` 로 적는다.
--resting 을 주면 429 를 준 host 를 그 파일에 한 줄씩 더하고, 그 파일에 있는 host 는 처음부터 부르지 않는다.
stdout 첫 줄은 `폴더` 와 새 폴더의 경로, 이어서 index.tsv 와 같은 줄, 마지막 줄은 `열림 <n> 막힘 <n> 쉼 <n>`.
상태는 `열림`, `막힘(<이유>)`, `쉼(429)` 가운데 하나다. 없는 칸은 `~` 다.
종료 0 전부 열림 / 1 막힘이나 쉼 있음 / 5 인자 오류
"""
import argparse
import http.client
import re
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zlib
from html.parser import HTMLParser
from pathlib import Path
from typing import Callable, NamedTuple, Optional
from urllib.parse import urlparse

BROWSER_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"
)
TIMEOUT_SECONDS = 30
SAME_HOST_PAUSE_SECONDS = 1.5
MAX_BODY_BYTES = 30 * 1024 * 1024
TOO_MANY_REQUESTS = 429
SUCCESS_STATUSES = range(200, 300)
ALLOWED_SCHEMES = ("http", "https")
ABSENT = "~"
OPEN = "열림"
RESTING = "쉼(429)"
GZIP_OR_ZLIB_WINDOW = 47
UTF8_DROPPING_BYTE_ORDER_MARK = "utf-8-sig"
CHARSET_IN_HEADER = re.compile(r"charset\s*=\s*[\"']?([\w.:-]+)", re.I)
CHARSET_IN_MARKUP = re.compile(rb"<meta[^>]+charset\s*=\s*[\"']?\s*([\w.:-]+)", re.I)
MARKUP_SNIFF_BYTES = 4096
HTML_OPENING = re.compile(rb"\s*(?:<!doctype\s+html|<html\b)", re.I)
UNREAD_ELEMENTS = {"script", "style"}
LINE_BREAKING_ELEMENTS = {
    "address", "article", "aside", "blockquote", "br", "dd", "div", "dl", "dt", "figcaption", "footer",
    "h1", "h2", "h3", "h4", "h5", "h6", "header", "hr", "li", "main", "nav", "ol", "p", "pre", "section",
    "table", "td", "th", "title", "tr", "ul",
}
EXTENSION_BY_CONTENT_TYPE = {
    "text/html": "html",
    "application/xhtml+xml": "html",
    "application/json": "json",
    "text/plain": "text",
    "text/vtt": "text",
    "text/csv": "text",
    "text/markdown": "text",
    "application/pdf": "pdf",
    "image/png": "png",
    "image/jpeg": "jpg",
    "image/gif": "gif",
    "image/webp": "webp",
}
TEXT_EXTENSIONS = {"html", "json", "xml", "text"}


class Response(NamedTuple):
    status: int
    final_url: str
    content_type: str
    content_encoding: str
    body: bytes
    body_was_cut: bool


class Unreachable(Exception):
    pass


class Row(NamedTuple):
    number: str
    state: str
    http_status: str
    text_characters: str
    requested_url: str
    final_url: str
    received_file: str
    text_file: str

    def as_line(self) -> str:
        return "\t".join(re.sub(r"\s+", " ", field) for field in self) + "\n"


class HttpOnlyRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urlparse(newurl).scheme.lower() not in ALLOWED_SCHEMES:
            raise urllib.error.HTTPError(newurl, code, "http·https 가 아닌 곳으로 보내는 redirect", headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def request_for(url: str, user_agent: str) -> urllib.request.Request:
    return urllib.request.Request(url, headers={"User-Agent": user_agent, "Accept": "*/*"})


def open_over_network(url: str, user_agent: str) -> Response:
    opener = urllib.request.build_opener(HttpOnlyRedirects)
    try:
        with opener.open(request_for(url, user_agent), timeout=TIMEOUT_SECONDS) as reply:
            body = reply.read(MAX_BODY_BYTES + 1)
            return Response(
                status=reply.status,
                final_url=reply.geturl(),
                content_type=reply.headers.get("Content-Type", ""),
                content_encoding=reply.headers.get("Content-Encoding", ""),
                body=body[:MAX_BODY_BYTES],
                body_was_cut=len(body) > MAX_BODY_BYTES,
            )
    except urllib.error.HTTPError as refused:
        if refused.fp is not None:
            refused.close()
        return Response(refused.code, refused.filename or url, "", "", b"", False)
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as failure:
        raise Unreachable(type(failure).__name__) from failure


def host_of(url: str) -> str:
    try:
        host = (urlparse(url).hostname or "").lower()
    except ValueError:
        return ""
    return host[4:] if host.startswith("www.") else host


def is_fetchable(url: str) -> bool:
    return bool(host_of(url)) and urlparse(url).scheme.lower() in ALLOWED_SCHEMES


def file_stem(number: str, url: str) -> str:
    safe_host = re.sub(r"[^a-z0-9.-]", "-", host_of(url)).strip(".-")[:60]
    return f"{number}-{safe_host}" if safe_host else number


def media_type(content_type: str) -> str:
    return content_type.split(";")[0].strip().lower()


def extension_for(content_type: str, body: bytes) -> str:
    media = media_type(content_type)
    if media in EXTENSION_BY_CONTENT_TYPE:
        return EXTENSION_BY_CONTENT_TYPE[media]
    if media.endswith("+json"):
        return "json"
    if media.endswith(("/xml", "+xml")):
        return "xml"
    if media.startswith("text/"):
        return "text"
    if not media and HTML_OPENING.match(body):
        return "html"
    return "bin"


def decompressed(body: bytes, content_encoding: str) -> Optional[bytes]:
    if content_encoding.strip().lower() not in ("gzip", "x-gzip", "deflate"):
        return body
    inflater = zlib.decompressobj(GZIP_OR_ZLIB_WINDOW)
    try:
        inflated = inflater.decompress(body, MAX_BODY_BYTES + 1)
    except zlib.error:
        return body
    return None if len(inflated) > MAX_BODY_BYTES else inflated


def charset_of(content_type: str, body: bytes) -> str:
    in_header = CHARSET_IN_HEADER.search(content_type)
    if in_header:
        return in_header.group(1)
    in_markup = CHARSET_IN_MARKUP.search(body[:MARKUP_SNIFF_BYTES])
    return in_markup.group(1).decode("ascii", "replace") if in_markup else "utf-8"


def decoded(body: bytes, charset: str) -> str:
    codec = UTF8_DROPPING_BYTE_ORDER_MARK if charset.lower() in ("utf-8", "utf8") else charset
    try:
        return body.decode(codec, errors="replace")
    except LookupError:
        return body.decode(UTF8_DROPPING_BYTE_ORDER_MARK, errors="replace")


class BodyText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.pieces = []
        self.unread_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in UNREAD_ELEMENTS:
            self.unread_depth += 1
        elif tag in LINE_BREAKING_ELEMENTS:
            self.pieces.append("\n")

    def handle_endtag(self, tag):
        if tag in UNREAD_ELEMENTS:
            self.unread_depth = max(0, self.unread_depth - 1)
        elif tag in LINE_BREAKING_ELEMENTS:
            self.pieces.append("\n")

    def handle_data(self, data):
        if not self.unread_depth:
            self.pieces.append(data)


def text_of_html(markup: str) -> str:
    reader = BodyText()
    reader.feed(markup)
    reader.close()
    lines = (re.sub(r"[ \t\r\f\v ]+", " ", line).strip() for line in "".join(reader.pieces).split("\n"))
    return "\n".join(line for line in lines if line) + "\n"


def body_text(extension: str, body: bytes, content_type: str) -> Optional[str]:
    if extension not in TEXT_EXTENSIONS:
        return None
    characters = decoded(body, charset_of(content_type, body))
    return text_of_html(characters) if extension == "html" else characters


def blocked(reason: str) -> str:
    return f"막힘({reason})"


def read_resting_hosts(resting_file: Optional[Path]) -> set:
    if resting_file is None or not resting_file.is_file():
        return set()
    return {line.strip() for line in resting_file.read_text(encoding="utf-8").splitlines() if line.strip()}


def remember_resting_host(resting_file: Optional[Path], host: str) -> None:
    if resting_file is None:
        return
    resting_file.parent.mkdir(parents=True, exist_ok=True)
    with resting_file.open("a", encoding="utf-8") as hosts:
        hosts.write(host + "\n")


def fetch_one(number: str, url: str, folder: Path, open_url: Callable[[str, str], Response], user_agent: str) -> Row:
    def unsaved(state: str, http_status: str = ABSENT, final_url: str = ABSENT) -> Row:
        return Row(number, state, http_status, ABSENT, url, final_url, ABSENT, ABSENT)

    try:
        response = open_url(url, user_agent)
    except Unreachable as failure:
        return unsaved(blocked(f"연결 실패 {failure}"))
    status = str(response.status)
    if response.status not in SUCCESS_STATUSES:
        return unsaved(blocked(f"HTTP {status}"), status, response.final_url)
    body = None if response.body_was_cut else decompressed(response.body, response.content_encoding)
    if body is None:
        return unsaved(blocked("크기 초과"), status, response.final_url)
    if not body.strip():
        return unsaved(blocked("빈 본문"), status, response.final_url)
    extension = extension_for(response.content_type, body)
    stem = file_stem(number, url)
    received_file = f"{stem}.{extension}"
    (folder / received_file).write_bytes(body)
    text = body_text(extension, body, response.content_type)
    if text is None:
        return Row(number, OPEN, status, ABSENT, url, response.final_url, received_file, ABSENT)
    text_file = f"{stem}.txt"
    (folder / text_file).write_text(text, encoding="utf-8")
    return Row(number, OPEN, status, str(len(text.strip())), url, response.final_url, received_file, text_file)


def fetch_all(
    urls: list,
    folder: Path,
    open_url: Callable[[str, str], Response] = open_over_network,
    pause: Callable[[float], None] = time.sleep,
    resting_file: Optional[Path] = None,
    user_agent: str = BROWSER_USER_AGENT,
) -> list:
    resting_hosts = read_resting_hosts(resting_file)
    requested_hosts = set()
    rows = []
    for position, url in enumerate(urls, start=1):
        number = f"{position:03d}"
        host = host_of(url)
        if not is_fetchable(url):
            rows.append(Row(number, blocked("http·https 가 아님"), ABSENT, ABSENT, url, ABSENT, ABSENT, ABSENT))
            continue
        if host in resting_hosts:
            rows.append(Row(number, RESTING, ABSENT, ABSENT, url, ABSENT, ABSENT, ABSENT))
            continue
        if host in requested_hosts:
            pause(SAME_HOST_PAUSE_SECONDS)
        requested_hosts.add(host)
        row = fetch_one(number, url, folder, open_url, user_agent)
        if row.http_status == str(TOO_MANY_REQUESTS):
            resting_hosts.add(host)
            remember_resting_host(resting_file, host)
        rows.append(row)
    (folder / "index.tsv").write_text("".join(row.as_line() for row in rows), encoding="utf-8")
    return rows


def summary_of(rows: list) -> str:
    opened = sum(row.state == OPEN for row in rows)
    rested = sum(row.state == RESTING for row in rows)
    return f"열림 {opened} 막힘 {len(rows) - opened - rested} 쉼 {rested}"


def new_empty_folder(parent: Path) -> Path:
    parent.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix="fetch-", dir=parent))


class UsageError(Exception):
    pass


class Arguments(argparse.ArgumentParser):
    def error(self, message):
        raise UsageError(message)


def main(argv: list, open_url: Callable[[str, str], Response] = open_over_network, pause=time.sleep) -> int:
    parser = Arguments(prog="fetch.py", add_help=False)
    parser.add_argument("--into", required=True)
    parser.add_argument("--resting")
    parser.add_argument("--user-agent", default=BROWSER_USER_AGENT)
    parser.add_argument("urls", nargs="+")
    try:
        arguments = parser.parse_args(argv)
    except UsageError:
        print(__doc__, file=sys.stderr)
        return 5
    folder = new_empty_folder(Path(arguments.into))
    rows = fetch_all(
        arguments.urls,
        folder,
        open_url=open_url,
        pause=pause,
        resting_file=Path(arguments.resting) if arguments.resting else None,
        user_agent=arguments.user_agent,
    )
    print(f"폴더\t{folder}")
    sys.stdout.write("".join(row.as_line() for row in rows))
    print(summary_of(rows))
    return 0 if all(row.state == OPEN for row in rows) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
