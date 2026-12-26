"""Every request these tools make to a node goes through here.

https: the certificate is checked. A node with a certificate of its own (EmerSSL, an EmerDNS name):
    REQUESTS_CA_BUNDLE=/path/to/that-ca.pem ./ls
http: only where the network itself encrypts, Tor, I2P and Yggdrasil, or on this machine.

The kill switch: once something readable was about to leave (see NessKeys/Sealed.py), nothing more is
sent until a person has looked into it and deleted the stop file.
"""
import ipaddress
import os
import socket
from pathlib import Path
from urllib.parse import urlsplit

import requests

from NessKeys.exceptions.NodeError import NodeError

STOP = Path.home() / ".privateness-keys" / "STOPPED"
YGGDRASIL = ipaddress.ip_network("200::/7")
TIMEOUT = (20, 120)


def stop(why: str):
    STOP.parent.mkdir(mode=0o700, exist_ok=True)
    STOP.write_text(why + "\n")
    raise NodeError("STOPPED: " + why)


def _allowed(url: str):
    if STOP.exists():
        raise NodeError("STOPPED: {} Nothing is sent. Find out why, then delete {}".format(STOP.read_text().strip(), STOP))
    parts = urlsplit(url)
    host = parts.hostname or ""
    if parts.scheme == "https" or host.endswith((".onion", ".i2p")):
        return
    if parts.scheme == "http":
        try:
            found = {ipaddress.ip_address(a[4][0].split("%")[0]) for a in socket.getaddrinfo(host, None)}
        except OSError:
            raise NodeError("{} has no address here".format(host))
        if found and all(a.is_loopback or a in YGGDRASIL for a in found):
            return
    raise NodeError("{} would be asked in clear. Use https, or its Tor, I2P or Yggdrasil address".format(host))


def _ask(method: str, url: str, **more):
    _allowed(url)
    try:
        return requests.request(method, url, timeout=TIMEOUT, allow_redirects=False, **more)
    except requests.exceptions.SSLError:
        raise NodeError("the certificate of {} can't be trusted".format(urlsplit(url).hostname))
    except requests.exceptions.RequestException as e:
        raise NodeError("no answer from {} ({})".format(urlsplit(url).hostname, type(e).__name__))


def get(url: str, **more):
    return _ask("GET", url, **more)


def post(url: str, data=None, **more):
    return _ask("POST", url, data=data, **more)
