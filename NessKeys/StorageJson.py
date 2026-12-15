from NessKeys.interfaces.Storage import Storage
import json, os

class StorageJson(Storage):
    # Key files hold private keys, seeds and RPC (Remote Procedure Call) passwords,
    # so they are written readable and writable by their owner only (mode 0600).
    FILE_MODE = 0o600

    def save(self, keydata: dict, filename: str):
        # os.open() applies the mode when the file is created, so a new key file is
        # never readable by other accounts, not even for a moment.
        fd = os.open(filename, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, self.FILE_MODE)

        # A file that already existed keeps its old mode with os.open(),
        # so tighten it before the new content is written.
        try:
            if hasattr(os, 'fchmod'):
                os.fchmod(fd, self.FILE_MODE)
            else:
                os.chmod(filename, self.FILE_MODE)
        except OSError:
            pass

        with os.fdopen(fd, "w") as f:
            f.write(json.dumps(keydata, indent=4))

    def restore(self, filename: str) -> dict|bool:
        if not os.path.exists(filename):
            return False
        f = open(filename, "r")
        result = f.read()
        f.close()

        return json.loads(result)
