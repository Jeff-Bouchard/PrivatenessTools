import math
import os
import re

import NessKeys.interfaces.Cryptor as Cryptor
from NessKeys.interfaces.output import output as ioutput
from NessKeys.Sealed import seal, unseal, write_whole, is_sealed, PLAIN, Broken

from framework.GLOBAL import GLOBAL


class BlockCryptor:
    """Files. New ones are sealed (Sealed.py). The cipher and its short key only open old ones."""

    def __init__(self, cryptor: Cryptor, secret: bytes, output: ioutput, block_size = 1048576):
        self.block_size = block_size
        self.cryptor = cryptor
        self.output = output
        self.secret = secret

    def __tick(self, filename: str, what: str):
        blocks = max(1, math.ceil(os.path.getsize(filename) / PLAIN))

        def tick(done: int):
            if GLOBAL.halt:
                print("* {} stopped *".format(what))
                GLOBAL.fn_halt()
                exit()
            if GLOBAL.fn_paused():
                print("* {} paused *".format(what))
                exit()
            GLOBAL.fn_progress(min(100, round(done * 100 / blocks)))

        return tick

    def encrypt(self, filename_in: str, filename_out: str):
        with open(filename_in, "rb") as f_in:
            write_whole(filename_out, lambda f_out: seal(f_in, f_out, self.secret, self.__tick(filename_in, "Encryption"), os.path.basename(filename_out)))

    def check(self, filename: str):
        """Opens the whole file again without keeping anything. Raises Broken."""
        with open(filename, "rb") as f_in:
            unseal(f_in, None, self.secret, name=os.path.basename(filename))

    def decrypt(self, filename_in: str, filename_out: str):
        with open(filename_in, "rb") as f_in:
            sealed = is_sealed(f_in.read(8))
            # Only a file an older version named (abcd.12) may be in the old format. A node can't choose it.
            if not sealed and not re.fullmatch(r"[a-z]{4}\.\d\d", os.path.basename(filename_in)):
                raise Broken("not a sealed file")
            f_in.seek(0)
            tick = self.__tick(filename_in, "Decryption")
            write_whole(filename_out, lambda f_out:
                unseal(f_in, f_out, self.secret, tick, os.path.basename(filename_in)) if sealed else self.__old(f_in, f_out, tick))

        if not sealed:
            self.output.line("")
            self.output.line("This file comes from an older version, which could not tell whether a file was altered.")
            self.output.line("Look at it, then upload it again.")

    def __old(self, f_in, f_out, tick):
        key = self.secret[:self.cryptor.getBlockSize()]
        done = 0
        while True:
            block = f_in.read(self.block_size)
            if not block:
                return
            f_out.write(self.cryptor.decrypt(block, key))
            done += 1
            tick(done)
