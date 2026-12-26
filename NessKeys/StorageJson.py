from NessKeys.interfaces.Storage import Storage
from NessKeys.Sealed import write_whole
import json, os

class StorageJson(Storage):
    def save(self, keydata: dict, filename: str):
        write_whole(filename, lambda f: f.write(json.dumps(keydata, indent=4).encode()))

    def restore(self, filename: str) -> dict|bool:
        if not os.path.exists(filename):
            return False
        f = open(filename, "r")
        result = f.read()
        f.close()

        return json.loads(result)