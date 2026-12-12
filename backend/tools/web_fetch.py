import html
import ipaddress
import re
import socket
import urllib.error
import urllib.parse
import urllib.request

from backend.tools.base import Tool, ToolContext, ToolError

TIMEOUT = 10
MAX_BYTES = 2_000_000
MAX_TEXT = 8_000
MAX_REDIRECTS = 4


def check_url(url: str) -> str:
    """Allow only public http(s) addresses, so the agent cannot reach this server or the local network."""
    parts = urllib.parse.urlparse(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise ToolError("Give a full web address starting with http:// or https://")
    try:
        addresses = {info[4][0] for info in socket.getaddrinfo(parts.hostname, parts.port or None)}
    except (socket.gaierror, UnicodeError):
        raise ToolError(f"Cannot find the website '{parts.hostname}'.")
    for address in addresses:
        ip = ipaddress.ip_address(address.split("%")[0])
        if not ip.is_global:
            raise ToolError("Only public websites can be opened, not local or private addresses.")
    return url


class _CheckedRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        check_url(urllib.parse.urljoin(req.full_url, newurl))
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_CheckedRedirect.max_redirections = MAX_REDIRECTS


def download(url: str) -> tuple[str, str]:
    """Return (content type, body text). Tests replace this function."""
    opener = urllib.request.build_opener(_CheckedRedirect)
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 AgentOS"})
    with opener.open(request, timeout=TIMEOUT) as response:
        kind = response.headers.get("Content-Type", "")
        body = response.read(MAX_BYTES + 1)
        charset = response.headers.get_content_charset() or "utf-8"
    if len(body) > MAX_BYTES:
        body = body[:MAX_BYTES]
    return kind, body.decode(charset, errors="replace")


def page_text(page: str) -> tuple[str, str]:
    title = re.search(r"<title[^>]*>(.*?)</title>", page, re.S | re.I)
    page = re.sub(r"<(script|style|noscript|svg|head)[^>]*>.*?</\1>", " ", page, flags=re.S | re.I)
    page = re.sub(r"<(br|p|div|li|h[1-6]|tr)[^>]*>", "\n", page, flags=re.I)
    text = html.unescape(re.sub(r"<[^>]+>", " ", page))
    text = "\n".join(re.sub(r"[ \t\xa0]+", " ", line).strip() for line in text.splitlines())
    text = re.sub(r"\n{2,}", "\n", text).strip()
    return (html.unescape(title.group(1)).strip() if title else ""), text


def run(args: dict, ctx: ToolContext):
    url = str(args.get("url") or "").strip()
    check_url(url)
    try:
        kind, body = download(url)
    except ToolError:
        raise
    except urllib.error.HTTPError as e:
        raise ToolError(f"The website answered with error {e.code}.")
    except Exception as e:
        raise ToolError(f"Could not open the page: {e}")
    if "html" in kind or body.lstrip()[:15].lower().startswith(("<!doctype", "<html")):
        title, text = page_text(body)
    elif kind.startswith("text/") or "json" in kind or not kind:
        title, text = "", body.strip()
    else:
        raise ToolError(f"This page is not text ({kind.split(';')[0]}), so it cannot be read.")
    if not text:
        raise ToolError("The page has no readable text (it may need JavaScript).")
    cut = len(text) > MAX_TEXT
    return {"url": url, "title": title, "text": text[:MAX_TEXT], "cut": cut}


TOOL = Tool(
    name="web_fetch",
    description="Open one public web page (for example a job post or a company's About page) and "
                "return its title and main text. Use web_search first to find the address.",
    args={"url": "full address starting with https://"},
    run=run,
)
