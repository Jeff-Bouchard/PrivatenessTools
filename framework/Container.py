from NessKeys.KeyManager import KeyManager
from NessKeys.StorageJson import StorageJson
from NessKeys.KeyMakerNess import KeyMakerNess
from NessKeys.FileManager import FileManager
from NessKeys.NodeManager import NodeManager

from services.node import node
from services.files import files

from NessKeys.interfaces.output import output as ioutput

from NessKeys.ConsoleOutput import ConsoleOutput


from NessKeys.Sealed import Broken
from NessKeys.exceptions.NodeError import NodeError
from NessKeys.exceptions.AuthError import AuthError
from NessKeys.exceptions.NodeNotSelected import NodeNotSelected
from NessKeys.exceptions.NodeNotFound import NodeNotFound
from NessKeys.exceptions.FileNotExist import FileNotExist
from NessKeys.exceptions.DirNotExist import DirNotExist
from NessKeys.exceptions.UsersKeyDoesNotExist import UsersKeyDoesNotExist
from NessKeys.exceptions.NodesFileDoesNotExist import NodesFileDoesNotExist
from NessKeys.exceptions.MyNodesFileDoesNotExist import MyNodesFileDoesNotExist

import sys

KNOWN = {
    Broken: lambda e: "Refused: {}".format(e),
    NodeError: lambda e: "Error: {}".format(e.error),
    AuthError: lambda e: "The answer is not signed by this node",
    NodeNotSelected: lambda e: "Current node is not set or not joined, try: ./node sel <node_url>",
    NodeNotFound: lambda e: "NODE '{}' is not in nodes list, try: ./nodes-update".format(e.node),
    FileNotExist: lambda e: "File {} not found".format(e.filename),
    DirNotExist: lambda e: "Directory {} does not exist".format(e.id),
    UsersKeyDoesNotExist: lambda e: "No user yet, try: ./keygen user <username> 5",
    NodesFileDoesNotExist: lambda e: "NODES LIST file not found, try: ./nodes-update",
    MyNodesFileDoesNotExist: lambda e: "Current node is not set, try: ./node sel <node_url>",
}

def one_line(kind, error, trace, other=sys.excepthook):
    if kind in KNOWN:
        print(KNOWN[kind](error))
    else:
        other(kind, error, trace)

sys.excepthook = one_line


class Container:
    def KeyManager() -> KeyManager:
        storage = StorageJson()
        maker = KeyMakerNess()
        return KeyManager(storage, maker)

    def NodeService() -> node:
        km = Container.KeyManager()
        return node(km.getUsersKey(), km.getNodesKey(), km.getMyNodesKey(), Container.output())

    def FilesService() -> files:
        km = Container.KeyManager()
        return files(km.getUsersKey(), km.getNodesKey(), km.getMyNodesKey(), km.getFilesKey(), km.getDirectoriesKey(), km.getBackupKey(), Container.output())

    def NodeManager() -> NodeManager:
        return NodeManager(Container.KeyManager(), Container.NodeService())

    def FileManager() -> FileManager:
        def ns ():
             return Container.NodeService()
        def fs ():
             return Container.FilesService()
             
        return FileManager(Container.KeyManager(), ns, fs)

    def output() -> ioutput:
        return ConsoleOutput()
