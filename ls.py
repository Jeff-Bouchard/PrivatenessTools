import os
import sys

from framework.Container import Container

from NessKeys.exceptions.MyNodesFileDoesNotExist import MyNodesFileDoesNotExist
from NessKeys.exceptions.NodesFileDoesNotExist import NodesFileDoesNotExist
from NessKeys.exceptions.NodeNotFound import NodeNotFound
from NessKeys.exceptions.NodeError import NodeError
from NessKeys.exceptions.AuthError import AuthError
from NessKeys.exceptions.NodeNotSelected import NodeNotSelected

import requests


class Lister:

    def __manual(self):
        print("*** Current directory listing")
        print("### USAGE:")
        print("#### List files (current directory)")
        print(" ./ls")
        print("#### RAW list files (as they are stored on service node)")
        print(" ./ls raw")

    def process(self):

        if len(sys.argv) == 1:
            fm = Container.FileManager()

            try:
                fm.initKeys()
                fm.saveKeys()
                fm.ls()

            except MyNodesFileDoesNotExist as e:
                print("MY NODES file not found.")
                print("RUN ./node sel node-url")
                sys.exit(1)
            except NodesFileDoesNotExist as e:
                print("NODES LIST file not found.")
                print("RUN ./nodes-update node node-url")
                sys.exit(1)
            except NodeNotFound as e:
                print("NODE '{}' is not in nodes list".format(e.node))
                sys.exit(1)
            except NodeError as e:
                print("Error: " + e.error)
                sys.exit(1)
            except AuthError as e:
                print("The answer is not signed by this node")
                sys.exit(1)
            except NodeNotSelected as e:
                print(
                    "Current node is not set or not joined, try: ./node sel <node_url>"
                )
                sys.exit(1)

        elif len(sys.argv) == 2 and sys.argv[1].lower() == "raw":
            fm = Container.FileManager()

            try:
                fm.initKeys()
                fm.saveKeys()
                fm.raw()

            except MyNodesFileDoesNotExist as e:
                print("MY NODES file not found.")
                print("RUN ./node sel node-url")
                sys.exit(1)
            except NodesFileDoesNotExist as e:
                print("NODES LIST file not found.")
                print("RUN ./nodes-update node node-url")
                sys.exit(1)
            except NodeNotFound as e:
                print("NODE '{}' is not in nodes list".format(e.node))
                sys.exit(1)
            except NodeError as e:
                print("Error: " + e.error)
                sys.exit(1)
            except AuthError as e:
                print("The answer is not signed by this node")
                sys.exit(1)
            except NodeNotSelected as e:
                print(
                    "Current node is not set or not joined, try: ./node sel <node_url>"
                )
                sys.exit(1)

        else:
            self.__manual()


ls = Lister()
ls.process()
