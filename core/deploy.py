"""Production mode (PORTLENS_PRODUCTION=1): settings a site deployment must have, checked once when the server starts,
so a closed-network install cannot quietly run with a cloud model, outside telemetry or cookies sent over plain http."""
import ipaddress
import os
import socket
from urllib.parse import urlparse


def production():
    return os.environ.get("PORTLENS_PRODUCTION") == "1"


def on_site(url):
    """True when every address the URL's host resolves to is on this machine or a private network."""
    host = urlparse(url).hostname
    if not host:
        return False
    try:
        addresses = {a[4][0] for a in socket.getaddrinfo(host, None)}
    except OSError:
        return False
    return bool(addresses) and all(ipaddress.ip_address(a.split("%")[0]).is_private or
                                   ipaddress.ip_address(a.split("%")[0]).is_loopback for a in addresses)


def problems():
    """What stops a production start, in plain words; empty when there is nothing."""
    if not production():
        return []
    out = []
    if os.environ.get("PORTLENS_HTTPS") != "1":
        out.append("Serve it over https and set PORTLENS_HTTPS=1, so sign-in cookies never travel in plain text.")
    for name in ("PORTLENS_VLM_URL", "LANGFUSE_HOST"):
        url = os.environ.get(name)
        if url and not on_site(url) and os.environ.get("PORTLENS_ALLOW_OFF_SITE") != "1":
            out.append(f"{name} points outside the site network; technicians' words and photos would leave it.")
    if os.environ.get("LANGFUSE_PUBLIC_KEY") and not os.environ.get("LANGFUSE_HOST"):
        out.append("Langfuse is on without LANGFUSE_HOST: its cloud service would be used. Set an on-site host.")
    return out
