"""The one format that leaves this machine: files and the encrypted list of their names.

    MAGIC(8) | salt(32) | block | block | ... | last block

Each file has its own key: HKDF-SHA256(node key, salt, the name the node knows it by), so another
sealed file of the same person in its place is refused too. Each block is ChaCha20-Poly1305 over up to
1 MiB - 16 bytes, its nonce is the block number and whether it is the last one. So a changed, moved,
missing or added block, and a file cut short, are all refused. Nothing is written under its final
name before every block has been checked.

Files made by older versions (Salsa20 or AES per block) can still be opened, see BlockCryptor.
"""
import io
import os

from Crypto.Cipher import ChaCha20_Poly1305
from Crypto.Hash import SHA256
from Crypto.Protocol.KDF import HKDF
from Crypto.Random import get_random_bytes

MAGIC = b"NESSv2\x00\x01"
HEAD = len(MAGIC) + 32
BLOCK = 1024 ** 2
PLAIN = BLOCK - 16


class Broken(Exception):
    """Not sealed with this key, or altered since."""



def _cipher(key: bytes, number: int, last: bool, head: bytes):
    c = ChaCha20_Poly1305.new(key=key, nonce=number.to_bytes(11, "big") + bytes([last]))
    c.update(head)
    return c


def _file_key(secret: bytes, salt: bytes, name: str) -> bytes:
    if len(secret) < 16:
        raise ValueError("the key is too short")
    return HKDF(secret, 32, salt, SHA256, context=b"ness-file-v2|" + name.encode())


def seal(source, target, secret: bytes, tick=lambda done: None, name: str = ""):
    head = MAGIC + get_random_bytes(32)
    key = _file_key(secret, head[8:], name)
    target.write(head)
    number, data = 0, source.read(PLAIN)
    while True:
        following = source.read(PLAIN)
        text, tag = _cipher(key, number, not following, head).encrypt_and_digest(data)
        target.write(text + tag)
        tick(number + 1)
        if not following:
            return
        number, data = number + 1, following


def unseal(source, target, secret: bytes, tick=lambda done: None, name: str = ""):
    head = source.read(HEAD)
    if len(head) != HEAD or not head.startswith(MAGIC):
        raise Broken("not a sealed file")
    key = _file_key(secret, head[8:], name)
    number, data = 0, source.read(BLOCK)
    while True:
        following = source.read(BLOCK)
        try:
            text = _cipher(key, number, not following, head).decrypt_and_verify(data[:-16], data[-16:])
        except ValueError:
            raise Broken("block {} was altered, or the file is cut short, or it is another file".format(number + 1))
        if target is not None:
            target.write(text)
        tick(number + 1)
        if not following:
            return
        number, data = number + 1, following


def seal_bytes(data: bytes, secret: bytes) -> bytes:
    out = io.BytesIO()
    seal(io.BytesIO(data), out, secret)
    return out.getvalue()


def unseal_bytes(data: bytes, secret: bytes) -> bytes:
    out = io.BytesIO()
    unseal(io.BytesIO(data), out, secret)
    return out.getvalue()


def is_sealed(start: bytes) -> bool:
    return start.startswith(MAGIC)


def write_whole(path: str, fill):
    """fill(file) writes to <path>.part; it gets its name only when all of it is right."""
    part = path + ".part"
    try:
        with open(os.open(part, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as target:
            fill(target)
            target.flush()
            os.fsync(target.fileno())
        os.replace(part, path)
    finally:
        if os.path.exists(part):
            os.remove(part)
