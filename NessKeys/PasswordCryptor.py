from NessKeys.exceptions.CrcCheck import CrcCheck
from NessKeys.interfaces.Cryptor import Cryptor
from NessKeys.Sealed import seal_bytes, unseal_bytes, Broken
from Crypto.Hash import SHA256
from Crypto.Protocol.KDF import scrypt
from Crypto.Random import get_random_bytes

class PasswordCryptor:
    """Key bundles under a password: scrypt (128 MiB), then sealed. Bundles of older versions still open."""

    MARK = b"NESSpw2\x00"

    def __init__(self, cryptor: Cryptor, Password: str):
        self.cryptor = cryptor
        self.password = Password
        self.known = {}

    def __key(self, salt: bytes) -> bytes:
        if not salt in self.known:
            self.known[salt] = scrypt(self.password, salt, 32, 2 ** 17, 8, 1)
        return self.known[salt]

    def encrypt(self, data: bytes) -> bytes:
        salt = next(iter(self.known), None) or get_random_bytes(16)
        return self.MARK + salt + seal_bytes(data, self.__key(salt))

    def decrypt(self, data: bytes, crc_check: bytes) -> bytes:
        if data.startswith(self.MARK):
            try:
                return unseal_bytes(data[24:], self.__key(data[8:24]))
            except Broken:
                raise CrcCheck()

        decrypted = self.cryptor.decrypt(data, SHA256.new(data=bytes(self.password, 'utf8')).digest())

        if self.crc(decrypted) != crc_check:
            raise CrcCheck()

        return decrypted

    def crc(self, data: bytes) -> bytes:
        return SHA256.new(data=data).digest()
