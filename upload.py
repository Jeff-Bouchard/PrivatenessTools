import os
import sys
from base64 import b64encode
from base64 import b64decode
import uuid

from framework.Container import Container
from framework.GLOBAL import GLOBAL
from framework.ARGS import ARGS

from NessKeys.exceptions.MyNodesFileDoesNotExist import MyNodesFileDoesNotExist
from NessKeys.exceptions.NodesFileDoesNotExist import NodesFileDoesNotExist
from NessKeys.exceptions.NodeNotFound import NodeNotFound
from NessKeys.exceptions.FileNotExist import FileNotExist
from NessKeys.exceptions.NodeNotSelected import NodeNotSelected
from NessKeys.exceptions.NodeError import NodeError
from NessKeys.exceptions.AuthError import AuthError

import NessKeys.Prng as prng

import requests
import signal

def exit_fn (*args):
    GLOBAL.halt = True

signal.signal(signal.SIGINT, exit_fn)
signal.signal(signal.SIGTERM, exit_fn)

class Uploader:

    def __manual(self):
        print("*** File upload")
        print("### USAGE:")
        print("#### Encrypt a file and upload it. The node sees neither its name nor what is in it")
        print(" ./upload <path to your file to upload>")
        print(" ./upload enc <path to your file to upload>")

    def process(self):

        if ARGS.args(['help']) or ARGS.args(['-h']):
            self.__manual()

        elif ARGS.args([str]) or ARGS.args(['enc', str]) or ARGS.args(['encrypt', str]):
            filepath = sys.argv[-1]

            fm = Container.FileManager()
            
            try:
                fm.initKeys()
                fm.UploadEncrypt(filepath)
                fm.saveKeys()

            except FileNotExist as e:
                print("File '{}' does not exist".format(e.filename))
                sys.exit(1)
            except NodeNotSelected as e:
                print("Node '{}' is not joined".format(e.node_url))
                print("RUN ./node sel node-url")
                sys.exit(1)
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


        elif ARGS.args(['pub', str]) or ARGS.args(['public', str]):
            print("Files are never sent readable. Nothing was uploaded.")
            print("RUN ./upload <path to your file to upload>")
            sys.exit(1)

        else:
            self.__manual()

upd = Uploader()
upd.process()