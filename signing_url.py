"""ENG-05 Windows Authenticode description URL. Never read the caller's files."""
from ipaddress import ip_address
import os
import re
import socket

COMPANY = "https://iterhom.com"
LABEL = r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?"
# Restrict SignTool input to public HTTPS landing pages with unescaped paths.
PAGE = re.compile(rf"https://((?:{LABEL}\.)+[A-Za-z]{{2,63}})(/[A-Za-z0-9._~/-]*)?")


def signing_url(repository, visibility, override=""):
    if override:
        match = PAGE.fullmatch(override)
        if not match or len(override) > 2048:
            raise ValueError("Invalid application URL")
        host, path = match.groups()
        if (len(host) > 253 or host.lower().endswith((".local", ".internal", ".lan", ".home.arpa", ".localhost"))
                or any(part in (".", "..") for part in (path or "").split("/"))):
            raise ValueError("Expected a public application page")
        try:
            addresses = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
        except OSError:
            raise ValueError("Application hostname did not resolve") from None
        for *_, endpoint in addresses:
            address = ip_address(endpoint[0])
            if not address.is_global or address.is_multicast or address.is_reserved:
                raise ValueError("Non-public application address")
        if not addresses:
            raise ValueError("No public application address")
        return override
    if visibility != "public":
        return COMPANY
    if not re.fullmatch(r"ITERHOM/[A-Za-z0-9][A-Za-z0-9_.-]{0,99}", repository):
        raise ValueError("Unexpected repository")
    return "https://github.com/" + repository


if __name__ == "__main__":
    url = signing_url(os.environ["GITHUB_REPOSITORY"], os.getenv("REPOSITORY_VISIBILITY"),
                      os.getenv("APPLICATION_URL", ""))
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
        print("url=" + url, file=output)
