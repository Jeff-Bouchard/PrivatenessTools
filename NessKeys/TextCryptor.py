from NessKeys.interfaces.Cryptor import Cryptor
from NessKeys.Sealed import seal_bytes, unseal_bytes, is_sealed

class TextCryptor:
    """Sealed with the whole key. The cipher is only there to open what older versions wrote."""

    def __init__(self, cryptor: Cryptor, key: bytes):
        self.cryptor = cryptor
        self.key = key

    def encrypt(self, data: bytes) -> bytes:
        return seal_bytes(data, self.key)

    def decrypt(self, data: bytes) -> bytes:
        if is_sealed(data):
            return unseal_bytes(data, self.key)

        return self.cryptor.decrypt(data, self.key[:self.cryptor.getBlockSize()])
