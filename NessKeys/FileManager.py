from NessKeys.exceptions.NodeError import NodeError
from NessKeys.KeyManager import KeyManager
import NessKeys.Prng as prng

from NessKeys.interfaces.NessKey import NessKey
from NessKeys.keys.Files import Files as FilesKey
from NessKeys.keys.Directories import Directories as DirectoriesKey
from NessKeys.keys.Encrypted import Encrypted

from NessKeys.exceptions.NodeNotFound import NodeNotFound
from NessKeys.exceptions.NodeNotSelected import NodeNotSelected
from NessKeys.exceptions.FileNotExist import FileNotExist
from NessKeys.exceptions.DirectoryNotEmpty import DirectoryNotEmpty
from NessKeys.exceptions.DirNotExist import DirNotExist

from base64 import b64encode
from base64 import b64decode
import uuid
import os
import json
from prettytable import PrettyTable
import humanize
from typing import Callable

from services.node import node
from services.files import files

from framework.GLOBAL import GLOBAL

class FileManager:

    def __init__(self, KeyManager: KeyManager, NodesService: Callable, FilesService: Callable):
        self.KeyManager = KeyManager
        self.fnNodesService = NodesService
        self.fnFilesService = FilesService
        self.NodesService = self.fnNodesService()
        self.FilesService = self.fnFilesService()

        self.current_node_name = self.KeyManager.getCurrentNodeName()

    def join(self, username: str = "", node_url: str = ""):        
        self.initKeys()
        
        if username != "":
            self.KeyManager.changeCurrentUser(username)
        else:
            username = self.KeyManager.getCurrentUser()

        if not self.KeyManager.isNodeInNodesList(node_url):
            raise NodeNotFound(node_url)

        shadowname = self.NodesService.joined(node_url)

        if shadowname == False:
            shadowname = self.NodesService.join(node_url)

        if not self.KeyManager.isNodeInMyNodes(username, node_url):
            entropy = self.KeyManager.getDefaultEntrophy()

            print(" *** Generating keys for node {} ...".format(node_url))

            generator = prng.UhePrng()

            for i in range (1, entropy):
                rand = ''
                with open('/dev/random', 'rb') as file:
                    rand = b64encode(file.read(1024)).decode('utf-8')
                    file.close()

                generator.add_entropy(rand, str(uuid.getnode()))

                print('+', end = " ", flush = True)

            print("")

            cipher =  self.KeyManager.getDefaultCipher()

            if cipher == 'salsa20':
                key = generator.string(32)
            elif cipher == 'aes':
                key = generator.string(32)

            for i in range (1, entropy):
                rand = ''
                with open('/dev/random', 'rb') as file:
                    rand = b64encode(file.read(1024)).decode('utf-8')
                    file.close()

                generator.add_entropy(rand, str(uuid.getnode()))

                print('+', end = " ", flush = True)

            print("")

            fskey = generator.string(16)
            

            self.KeyManager.saveCurrentNode(node_url, shadowname, b64encode(key.encode()).decode('utf-8'), b64encode(fskey.encode()).decode('utf-8'), cipher)


        self.KeyManager.changeCurrentNode(node_url)

        print("Node URL {} is joined with SHADOWNAME {}".format(node_url, shadowname))

    def ls(self):
        if not self.NodesService.joined(self.current_node_name):
            raise NodeNotSelected(self.current_node_name)

        files = self.FilesService.ls()

        if files != False:
            t = PrettyTable(['Shadowname', 'Filename', 'Size', 'Status', 'Share'])

            for shadowname in files:
                file = files[shadowname]
                t.add_row([shadowname, file['filename'], file['size'], file['status'], file['pub']])

            t.align = 'l'

            print(t)

            clear = [name for name in self.FilesService.readable()]

            if clear:
                print("")
                print("\033[1;31m !!! READABLE on the node, name and content: {} \033[0m".format(', '.join(clear)))
                print(" An older version sent these in clear. Get them (./download), remove them (./remove),")
                print(" then upload them again: they are always sealed now.")

    def raw(self):
        if not self.NodesService.joined(self.current_node_name):
            raise NodeNotSelected(self.current_node_name)

        files = self.FilesService.raw()

        if files != False:
            t = PrettyTable(['Filename', 'ID', 'Size'])
            t.align = 'l'

            for filename in files:
                t.add_row([filename, files[filename]['id'], files[filename]['size']])

            print(t)

    def cd(self, ID: int):
        if self.NodesService.joined(self.current_node_name):
            self.KeyManager.cd(ID)
        else:
            raise NodeNotSelected(self.current_node_name)

    def up(self):
        if self.NodesService.joined(self.current_node_name):
            self.KeyManager.up()
        else:
            raise NodeNotSelected(self.current_node_name)

    def top(self):
        if self.NodesService.joined(self.current_node_name):
            self.KeyManager.top()
        else:
            raise NodeNotSelected(self.current_node_name)

    def moveDir(self, ID: int, new_parent_id: int):
        if self.NodesService.joined(self.current_node_name):
            self.KeyManager.moveDir(ID, new_parent_id)
        else:
            raise NodeNotSelected(self.current_node_name)   

    def moveFile(self, shadowname: str, directory: int):
        if self.NodesService.joined(self.current_node_name):
            self.KeyManager.moveFile(shadowname, directory)
        else:
            raise NodeNotSelected(self.current_node_name)   

    def move(self, ID: str, directory: int):
        dir = self.KeyManager.getDirectory(directory)

        if dir == False:
            raise DirNotExist(directory)

        if self.KeyManager.isFile(ID) and self.KeyManager.getFile(ID) == False:
            raise FileNotExist(ID)

        if self.NodesService.joined(self.current_node_name):
            if self.KeyManager.isFile(ID):
                self.KeyManager.moveFile(ID, directory)
            else:
                self.KeyManager.moveDir(int(ID), directory)

    def fileinfo(self, shadowname: str):
        fileinfo =  self.FilesService.fileinfo(shadowname)

        if fileinfo != False:
            print(" *** fileinfo *** ")
            t = PrettyTable(['Param', 'value'])

            t.add_row(["File ID", fileinfo['id']])
            t.add_row(["Filename", fileinfo['filename']])
            t.add_row(["Shadowname", fileinfo['shadowname']])
            t.add_row(["Status", fileinfo['status']])
            t.add_row(["Filesize (local)", fileinfo['size_local']])
            t.add_row(["Filesize (remote)", fileinfo['size_remote']])
            t.add_row(["Filepath (local)", fileinfo['filepath']])
            t.add_row(["Public link", fileinfo['pub']])

            t.align = 'l'
            print(t)
        else:
            raise FileNotExist(shadowname)

    def remove(self, file_shadowname: str):
        if self.NodesService.joined(self.current_node_name):
            if not self.FilesService.remove(file_shadowname):
                raise FileNotExist(file_shadowname)

            self.KeyManager.removeFile(file_shadowname)

            for folder in ('_enc', '_dec'):
                left = os.path.join(os.getcwd(), folder, os.path.basename(file_shadowname))
                if os.path.exists(left):
                    os.remove(left)
        else:
            raise NodeNotSelected(self.current_node_name)

    def removeLocal(self, file_shadowname: str):
        if self.NodesService.joined(self.current_node_name):
            if self.KeyManager.getFile(file_shadowname) == False:
                raise FileNotExist(file_shadowname)
            
            self.FilesService.removeLocal(file_shadowname)
            self.KeyManager.clearFilePath(file_shadowname)

    def rename(self, ID: int, new_name: str):
        if self.NodesService.joined(self.current_node_name):
            self.KeyManager.rename(ID, new_name)
        else:
            raise NodeNotSelected(self.current_node_name)   


    def mkdir(self, parent_id: int, name: str) -> int:
        if self.NodesService.joined(self.current_node_name):
            self.KeyManager.mkdir(parent_id, name)
        else:
            raise NodeNotSelected(self.current_node_name)    

    def rmdir(self, ID: str):
        if self.NodesService.joined(self.current_node_name):
            if int(ID) == 0:
                return False

            if len(self.KeyManager.getFiles(ID)) > 0:
                dir = self.KeyManager.getDirectory(ID)
                raise DirectoryNotEmpty(dir['name'])

            if len(self.KeyManager.getDirectories(ID)) > 0:
                dir = self.KeyManager.getDirectory(ID)
                raise DirectoryNotEmpty(dir['name'])

            self.KeyManager.rmdir(ID)
        else:
            raise NodeNotSelected(self.current_node_name)         

    def jobs(self):
        if self.NodesService.joined(self.current_node_name):
            jobs = self.FilesService.jobs()

            t = PrettyTable(['Action', 'Shadowname', 'Filename', 'Size', 'Status', 'Share'])
            t.align = 'l'

            for shadowname in jobs:
                job = jobs[shadowname]
                t.add_row([job['action'], shadowname, job['filename'], job['size'], job['status'], job['pub']])

            print(t)
        else:
            raise NodeNotSelected(self.current_node_name)



    def quota(self):
        if not self.NodesService.joined(self.current_node_name):
            raise NodeNotSelected(self.current_node_name)

        quota = self.FilesService.quota()

        if quota != False:
            t = PrettyTable(['Param', 'value'])
            t.align = 'r'
            t.add_row(["Total", humanize.naturalsize(quota['total'])])
            t.add_row(["Used", humanize.naturalsize(quota['used'])])
            t.add_row(["Percentage", "{} %".format( round(quota['used'] * 100 / max(1, quota['total'])) )])
            t.add_row(["Free", humanize.naturalsize(quota['free'])])

            print(t)

        return True

    def tree(self):
        return self.KeyManager.tree()

    def download(self, shadowname: str, path: str = ""):
        node_name = self.KeyManager.getCurrentNodeName()

        if not self.NodesService.joined(node_name):
            raise NodeNotSelected(self.current_node_name)

        file = self.KeyManager.getFile(shadowname)

        if file == False:
            raise FileNotExist(shadowname)

        def ex_progress(km, shadowname):
            return lambda progress : km.setFileProgress(shadowname, progress)

        GLOBAL.fn_progress = ex_progress(self.KeyManager, shadowname)

        def ex_halt(km, shadowname):
            return lambda : km.setFilePaused(shadowname)

        GLOBAL.fn_halt = ex_halt(self.KeyManager, shadowname)

        def is_paused(km, shadowname):
            def ret():
                return km.isFilePaused(shadowname)

            return ret

        GLOBAL.fn_paused = is_paused(self.KeyManager, shadowname)

        self.KeyManager.setFileStatus(shadowname, 'w')

        if file['filename'] == shadowname:
            self.FilesService.download(shadowname, path)
        else:
            self.FilesService.download(shadowname)

        if file['filename'] != shadowname:
            self.KeyManager.setFileStatus(shadowname, 'd')
            self.FilesService.decrypt(shadowname, path)

        self.KeyManager.setFileStatus(shadowname, 'n')

    def UploadEncrypt(self, filepath: str):
        node_name = self.KeyManager.getCurrentNodeName()

        if not os.path.exists(filepath):
            raise FileNotExist(filepath)

        if not self.NodesService.joined(node_name):
            raise NodeNotSelected(node_name)

        filepath = os.path.abspath(filepath)
        shadowname = self.KeyManager.findEncUplFile(filepath)

        if shadowname == False:
            shadowname = self.KeyManager.addFile(filepath, 'e', self.KeyManager.getCurrentDir())

        def ex_progress(km, shadowname):
            return lambda progress : km.setFileProgress(shadowname, progress)

        GLOBAL.fn_progress = ex_progress(self.KeyManager, shadowname)

        def ex_halt(km, shadowname):
            return lambda : km.setFilePaused(shadowname)

        GLOBAL.fn_halt = ex_halt(self.KeyManager, shadowname)

        def is_paused(km, shadowname):
            def ret():
                return km.isFilePaused(shadowname)

            return ret

        GLOBAL.fn_paused = is_paused(self.KeyManager, shadowname)

        self.KeyManager.setFileStatus(shadowname, 'e')
        encpath, fresh = self.FilesService.encrypt(filepath, shadowname)
        self.KeyManager.setFileStatus(shadowname, 'u')
        self.FilesService.upload(encpath, shadowname, fresh)
        self.KeyManager.setFileStatus(shadowname, 'n')
        os.remove(encpath)

        return shadowname

    def pauseJob(self, shadowname: str):
        self.KeyManager.setFilePaused(shadowname)

    def runJob(self, shadowname: str):
        file = self.KeyManager.getFile(shadowname)

        if file == False:
            raise FileNotExist(shadowname)

        self.KeyManager.setFileRun(shadowname)

        if file['status'] in ('u', 'e'):
            self.UploadEncrypt(file['filepath'])
        elif file['status'] in ('w','d'):
            self.download(shadowname)

        print("*** Job on file {} is done".format(shadowname))

    def filesKeyExist(self):
        files_key_shadowname = self.KeyManager.getBackupKey().getFilesShadowname()
        return self.FilesService.fileExists(files_key_shadowname)

    def dirsKeyExist(self):
        dirs_key_shadowname = self.KeyManager.getBackupKey().getDirsShadowname()
        return self.FilesService.fileExists(dirs_key_shadowname)

    def uploadEncryptKey(self, key: NessKey, shadowname: str = ""):
        if shadowname == "":
            shadowname = self.KeyManager.genShadowname()

        keydata = key.compile()
        keydata = json.dumps(keydata)
        self.FilesService.uploadEncryptString(keydata, shadowname)

        return shadowname

    def uploadEncryptFilesKey(self):
        shadowname = self.KeyManager.getBackupKey().getFilesShadowname()
        self.uploadEncryptKey( self.KeyManager.getFilesKey(), shadowname)

    def uploadEncryptDirsKey(self):
        shadowname = self.KeyManager.getBackupKey().getDirsShadowname()
        self.uploadEncryptKey( self.KeyManager.getDirectoriesKey(), shadowname)

    def uploadEncryptEncryptedKey(self, key: Encrypted):
        return self.uploadEncryptKey(key)

    def downoadDeryptEncryptedKey(self, url: str) -> Encrypted:
        keydata = self.FilesService.downloadDecryptStringFromUrl(url)
        keydata = json.loads(keydata)

        key = self.KeyManager.createEncryptedKey('aes')
        key.load(keydata)
        self.KeyManager.saveKey(key)

    def downoadDeryptFilesKey(self):
        shadowname = self.KeyManager.getBackupKey().getFilesShadowname()
        keydata = self.FilesService.downloadDecryptString(shadowname)
        keydata = json.loads(keydata)

        key = self.KeyManager.getFilesKey()
        key.load(keydata)
        self.KeyManager.saveKey(key)

    def downoadDeryptDirsKey(self):
        shadowname = self.KeyManager.getBackupKey().getDirsShadowname()
        keydata = self.FilesService.downloadDecryptString(shadowname)
        keydata = json.loads(keydata)

        key = self.KeyManager.getDirectoriesKey()
        key.load(keydata)
        self.KeyManager.saveKey(key)

    def remoteFilesFileExist(self):
        shadowname = self.KeyManager.getBackupKey().getFilesShadowname()
        return self.FilesService.fileExists(shadowname)

    def remoteDirsFileExist(self):
        shadowname = self.KeyManager.getBackupKey().getDirsShadowname()
        return self.FilesService.fileExists(shadowname)

    def saveFilesAndDirectoriesFile(self):
        if self.KeyManager.getCurrentNodeName():
            self.uploadEncryptDirsKey()
            self.uploadEncryptFilesKey()

    def initDirectoriesAndFilesKey(self):
        recreate = False

        if self.KeyManager.hasDirectoriesKey():
            self.KeyManager.refreshDirectoriesKey()
        else:
            if self.NodesService.joined(self.current_node_name) and self.remoteDirsFileExist():
                self.downoadDeryptDirsKey()
            else:
                self.KeyManager.initDirectoriesKey()

            recreate = True

        if self.KeyManager.hasFilesKey():
            self.KeyManager.refreshFilesKey()
        else:
            if self.NodesService.joined(self.current_node_name) and self.remoteFilesFileExist():
                self.downoadDeryptFilesKey()
            else:
                self.KeyManager.initFilesKey()

            recreate = True

        if recreate:
            self.NodesService = self.fnNodesService()
            self.FilesService = self.fnFilesService()


    def initKeys(self):
        self.KeyManager.initSettings()
        self.KeyManager.initMyNodes()

        if self.current_node_name:
            if not self.KeyManager.getBackupKey():
                raise NodeError("no backup key yet. It seals the list of your files. RUN ./keygen backup 5, and write the seed down")

            self.initDirectoriesAndFilesKey()

    def saveKeys(self):
        if not self.NodesService.joined(self.current_node_name):
            raise NodeNotSelected(self.current_node_name)
            
        if self.KeyManager.getBackupKey():
            self.saveFilesAndDirectoriesFile()