from NessKeys.keys.MyNodes import MyNodes
from NessKeys.keys.Nodes import Nodes
from NessKeys.keys.Users import Users
from NessKeys.keys.Directories import Directories as DirectoriesKey
from NessKeys.keys.Files import Files as FilesKey
from NessKeys.keys.Backup import Backup as BackupKey

from NessKeys.exceptions.NodeNotFound import NodeNotFound
from NessKeys.exceptions.NodeError import NodeError
from NessKeys.exceptions.AuthError import AuthError

from Crypto.Hash import SHA3_256
from NessKeys.Sealed import is_sealed, Broken
from ness import Web
from base64 import b32encode
from base64 import b32decode

import json
from ness.NessAuth import NessAuth
import math
import os
import time
import requests
import humanize

from NessKeys.CryptorMaker import CryptorMaker
from NessKeys.BlockCryptor import BlockCryptor
from NessKeys.TextCryptor import TextCryptor
from NessKeys.interfaces.output import output as ioutput

from framework.GLOBAL import GLOBAL

class files:
    cipher_type = 'salsa20'
    block_size = 1024**2

    def __init__(self, Users: Users, nodes: Nodes, myNodes: MyNodes, filesKey: FilesKey, directoriesKey: DirectoriesKey, backupKey: BackupKey, output: ioutput):
        self.Users = Users
        self.nodes = nodes
        self.myNodes = myNodes

        current_node = self.myNodes.getCurrentNode()

        if len(current_node) == 2:
            self.username = current_node[0]
            self.node_name = current_node[1]
        else:
            self.username = ''
            self.node_name = ''

        self.node = self.myNodes.findNode(self.username, self.node_name)

        self.auth = NessAuth()

        self.filesKey = filesKey
        self.directoriesKey = directoriesKey

        self.backupKey = backupKey

        self.output = output

    
    def fileExists(self, shadowname: str):
        return self.fileinfo(shadowname) != False


    def dir(self):
        myNode = self.myNodes.findNode(self.username, self.node_name)
        currentNode = self.nodes.findNode(self.node_name)    
        
        if currentNode == False:
            raise NodeNotFound(self.node_name)

        shadowname = myNode['shadowname']

        url = currentNode['url'] + "/files/list"

        result = self.auth.get_by_two_way_encryption(
            url, 
            'test', 
            currentNode['public'], 
            self.Users.getPrivateKey(), 
            shadowname)

        if result['result'] == 'error':
            raise NodeError(result['error'])

        if not self.auth.verify_two_way_result(currentNode['verify'], result):
            raise AuthError()

        # PHP writes an empty list as []
        return json.loads(self.auth.decrypt_two_way_result(result, self.Users.getPrivateKey()))['files'] or {}

    def upload(self, filepath: str, file_shadowname: str, fresh: bool = False):
        with open(filepath, 'rb') as f:
            if not is_sealed(f.read(8)):
                Web.stop('a readable file was about to be sent.')

        myNode = self.myNodes.findNode(self.username, self.node_name)
        currentNode = self.nodes.findNode(self.node_name) 
        
        if currentNode == False:
            raise NodeNotFound(self.node_name)

        shadowname = myNode['shadowname']

        url = currentNode['url'] + ("/files/rewrite" if fresh else "/files/touch")

        result = self.auth.get_by_two_way_encryption(
            url, 
            'test', 
            currentNode['public'], 
            self.Users.getPrivateKey(), 
            shadowname, 
            {'filename': self.auth.encrypt(file_shadowname, currentNode['public'])})
        
        if result['result'] == 'error':
            # self.output.line(" ~~~ touch command FAILED ~~~ ")
            # self.output.line(result['error'])
            raise NodeError(result['error'])
        else:
            if self.auth.verify_two_way_result(currentNode['verify'], result):
                self.output.line(" *** File touch *** ")

                fileinfo = json.loads(self.auth.decrypt_two_way_result(
                    result, 
                    self.Users.getPrivateKey()))

                uploaded = fileinfo['size']
                file_size = os.path.getsize(filepath)

                if uploaded > file_size:
                    return self.upload(filepath, file_shadowname, True)

                if uploaded == file_size:
                    self.output.line (" *** Already uploaded *** ")
                    return True

                blocks = math.ceil((file_size - uploaded) / self.block_size)
                blocks_total = math.ceil(file_size / self.block_size)
                blocks_uploaded = math.ceil(uploaded / self.block_size)
                url = currentNode['url'] + "/files/append/" + fileinfo['id']
                # self.output.line(fileinfo)

                file = open(filepath, "rb")
                
                self.output.line("Uploading file from " + filepath)

                for i in range(blocks):
                    if GLOBAL.halt:
                        file.close()
                        print("* Upload stopped *")
                        GLOBAL.fn_halt()
                        exit()

                    if GLOBAL.fn_paused():
                        file.close()
                        print("* Upload Paused *")
                        exit()

                    file.seek(uploaded + (self.block_size * i))
                    data = file.read(self.block_size)

                    result = self.auth.post_data_by_auth_id(
                        data, 
                        url, 
                        self.Users.getPrivateKey(), 
                        currentNode['url'], 
                        currentNode['nonce'], 
                        self.Users.getUsername(), 
                        shadowname, 
                        self.Users.getNonce())

                    if result['result'] == 'error':
                        file.close()
                        raise NodeError(result['error'])
                    else:
                        if (blocks_uploaded + i) > 0:
                            GLOBAL.fn_progress(round((blocks_uploaded + i)*100/blocks_total))
                        # self.output.out("+")
                    # time.sleep(1)

                file.close()

                there = self.dir().get(file_shadowname, {}).get('size')
                if there != file_size:
                    raise NodeError("the node holds {} of {} bytes. Run the command again".format(there, file_size))

                GLOBAL.fn_progress(100)

                self.output.line ('')
                self.output.line (" *** UPLOADED *** ")
                self.output.line ("File shadowname: " + file_shadowname)
            else:
                raise AuthError()

        return True

    def __fileinfo(self, file_id: str):
        myNode = self.myNodes.findNode(self.username, self.node_name)
        currentNode = self.nodes.findNode(self.node_name) 
        
        if currentNode == False:
            raise NodeNotFound(self.node_name)

        shadowname = myNode['shadowname']

        url = currentNode['url'] + "/files/fileinfo"

        result = self.auth.get_by_two_way_encryption(
            url, 'test', 
            currentNode['public'], 
            self.Users.getPrivateKey(), 
            shadowname, 
            {'file_id': file_id})

        if result['result'] == 'error':
            raise NodeError(result['error'])
        else:
            if self.auth.verify_two_way_result(currentNode['verify'], result):

                fileinfo = json.loads(self.auth.decrypt_two_way_result(result, self.Users.getPrivateKey()))

                fileinfo['dl'] = currentNode['url'] + "/files/download/" + shadowname + "/" + fileinfo['id'] + "/" + self.auth.auth_id(self.Users.getPrivateKey(), currentNode['url'], currentNode["nonce"], self.Users.getUsername(), self.Users.getNonce())

                fileinfo['pub'] = self.__share(currentNode['url'], shadowname, fileinfo['filename'])

                return fileinfo
            else:
                raise AuthError()

        return True

    def __share(self, url: str, user_shadowname: str, filename: str) -> str:
        name = SHA3_256.new(bytes(user_shadowname + '-' + filename, 'utf-8')).digest()
        return url + '/files/pub/' + b32encode(name).decode('utf-8')

    def fileinfo(self, shadowname: str):
        dir = self.dir()

        if not shadowname in dir:
            return False

        info_node = self. __fileinfo(dir[shadowname]['id'])
        all_files = self.filesKey.getAllFiles(self.username, self.node_name)

        if shadowname in all_files:
            info_local = all_files[shadowname]
        else:
            info_local = {
                'filename': shadowname,
                'size': 0,
                'filepath': '',
                'status': 'n',
            }

        fileinfo = {
            'id': info_node['id'],
            'filename': info_local['filename'],
            'shadowname': shadowname,
            'status': self.__status(info_local),
            'size_local': info_local['size'],
            'size_remote': humanize.naturalsize(info_node['size']),
            'filepath': info_local['filepath'],
            'pub': info_node['pub']
        }

        if fileinfo['size_local'] != '':
            fileinfo['size_local'] = humanize.naturalsize(fileinfo['size_local'])

        return fileinfo

    def quota(self):
        myNode = self.myNodes.findNode(self.username, self.node_name)
        currentNode = self.nodes.findNode(self.node_name) 
        
        if currentNode == False:
            raise NodeNotFound(self.node_name)

        shadowname = myNode['shadowname']

        url = currentNode['url'] + "/files/quota"

        result = self.auth.get_by_two_way_encryption(url, 'test', currentNode['public'], self.Users.getPrivateKey(), shadowname)

        if result['result'] == 'error':
            self.output.line(" ~~~ quota command FAILED ~~~ ")
            self.output.line(result['error'])
            return False
        else:
            if self.auth.verify_two_way_result(currentNode['verify'], result):
                print(" *** User file storage quota *** ")
                quota = json.loads(self.auth.decrypt_two_way_result(result, self.Users.getPrivateKey()))
                return quota['quota']
            else:
                self.output.line(" ~~~ quota command FAILED ~~~ ")
                self.output.line(" Verifying signature failed ")

                return False

    def __download(self, file_id: str, real_filename: str, path: str = ''):
        myNode = self.myNodes.findNode(self.username, self.node_name)
        currentNode = self.nodes.findNode(self.node_name)    
        url_dl = currentNode['url'] + "/files/download/" + file_id
        
        if currentNode == False:
            raise NodeNotFound(self.node_name)

        shadowname = myNode['shadowname']

        fileinfo = self.__fileinfo(file_id)

        filename = fileinfo['filename']

        if path != '':
            if path[-1] != '/':
                path = path + '/'
            filename = path + filename
            real_filename = path + real_filename

        size = fileinfo['size']

        pos = os.path.getsize(real_filename) if os.path.exists(real_filename) else 0
        if pos >= size:                     # nothing to go on with: start over
            pos = 0
        f = open(os.open(real_filename, os.O_WRONLY | os.O_CREAT | (os.O_APPEND if pos else os.O_TRUNC), 0o600), 'ab' if pos else 'wb')
        # print (size, pos, filename, real_filename)
        blocks_downloaded = round(pos / self.block_size)

        headers = {'Range': 'bytes=' + str(pos) + '-'}

        responce = self.auth.get_responce_by_auth_id(
            url_dl, 
            self.Users.getPrivateKey(), 
            currentNode['url'], 
            currentNode['nonce'], 
            self.Users.getUsername(), 
            shadowname, 
            self.Users.getNonce(), 
            headers)
        # Only the bytes that were asked for. An error page is not a file.
        if responce.status_code != (206 if pos else 200) and not (pos == 0 and responce.status_code == 206):
            f.close()
            raise NodeError("answered {} instead of the file".format(responce.status_code))
        i = 0
        for block in responce.iter_content(chunk_size = self.block_size):
            if GLOBAL.halt:
                f.close()
                print("* Download stopped *")
                GLOBAL.fn_halt()
                exit()

            if GLOBAL.fn_paused():
                f.close()
                print("* Download Paused *")
                exit()
                
            f.write(block)
            GLOBAL.fn_progress(min(100, round((blocks_downloaded + i) * self.block_size * 100 / max(1, size))))
            i += 1

            # time.sleep(1)

        GLOBAL.fn_progress(100)

        f.close()

        got = os.path.getsize(real_filename)
        if got != size:
            if got > size:
                os.remove(real_filename)
            raise NodeError("{} of {} bytes arrived. Run the command again".format(got, size))

        self.output.line("")
        self.output.line(" *** DOWNLOAD OK *** ")

        return True

    def __remove(self, file_id: str):
        myNode = self.myNodes.findNode(self.username, self.node_name)
        currentNode = self.nodes.findNode(self.node_name)
        
        if currentNode == False:
            raise NodeNotFound(self.node_name)

        shadowname = myNode['shadowname']

        url = currentNode['url'] + "/files/remove"

        result = self.auth.get_by_two_way_encryption(
            url, 
            'test', 
            currentNode['public'], 
            self.Users.getPrivateKey(), 
            shadowname,
            {'file_id': file_id})
        
        if result['result'] == 'error':
            raise NodeError(result['error'])
        else:
            if self.auth.verify_two_way_result(currentNode['verify'], result):
                self.output.line(" *** File removed *** ")
                return True
            else:
                raise AuthError()


    def download(self, shadowname: str, path: str = ''):
        file = self.filesKey.getFile(self.username, self.node_name, shadowname)
        dir = self.dir()

        if shadowname in dir:

            if shadowname != file['filename']:          
                decr_path = os.getcwd() + '/_dec/'
                os.makedirs(decr_path, 0o700, exist_ok=True)
                self.__download(dir[shadowname]['id'], shadowname, decr_path)
            else:
                self.__download(dir[shadowname]['id'], file['filename'], path)

            return True
        else:
            return False


    def remove(self, shadowname: str):
        dir = self.dir()

        if shadowname in dir:
            self.__remove(dir[shadowname]['id'])
            return True
        else:
            return False


    def removeLocal(self, shadowname: str):
        file = self.filesKey.getFile(self.username, self.node_name, shadowname)
        if os.path.exists(file['filepath']):
            os.remove(file['filepath'])

    def __status(self, file: dict):
        if file['status'] == 'c':
            return 'Created'
        elif file['status'] == 'e':
            return 'Encrypting ({}%)'.format(file['progress'])
        elif file['status'] == 'u':
            return 'Uploading ({}%)'.format(file['progress'])
        elif file['status'] == 'n':
            return 'On Node'
        elif file['status'] == 'w':
            return 'Downloading ({}%)'.format(file['progress'])
        elif file['status'] == 'd':
            return 'Decrypting ({}%)'.format(file['progress'])


    def ls(self):
        myNode = self.myNodes.findNode(self.username, self.node_name)
        currentNode = self.nodes.findNode(self.node_name)
        currentDir = self.directoriesKey.getCurrentDir(self.username, self.node_name)
        currentDirName = self.directoriesKey.getCurrentName(self.username, self.node_name)

        if currentNode == False:
            raise NodeNotFound(self.node_name)

        node_shadowname = myNode['shadowname']

        dir = self.dir()

        if dir != False:
            files = self.filesKey.getFiles(self.username, self.node_name, currentDir)
            directories = self.directoriesKey.ls(self.username, self.node_name)
            result = {}
            
            for id in directories:
                result[id] = directories[id]
                result[id]['filename'] = '[' + directories[id]['name'] + ']'
                result[id]['size'] = ''
                result[id]['pub'] = ''
                result[id]['status'] = ''

            for shadowname in files:
                file = files[shadowname]
                if shadowname in dir:
                    dirf = dir[shadowname]

                    if shadowname == file['filename']:
                        pub = self.__share(currentNode['url'], node_shadowname, shadowname)
                    else:
                        pub = ""

                    file['size'] = humanize.naturalsize(dirf['size'])
                    file['pub'] = pub
                else:
                    file['size'] = ''
                    file['pub'] = ''

                file['status'] = self.__status(file)

                result[shadowname] = file

            self.output.line(" *** Contents of {}  ".format(currentDirName))

            return result
        else:
            return False


    def raw(self):
        return self.dir()

    def readable(self):
        """Files an older version sent in clear: the node knows them by their own name."""
        files, there = self.filesKey.getAllFiles(self.username, self.node_name), self.dir()
        return [name for name in files if name == files[name]['filename'] and name in there]

    def jobs(self):
        myNode = self.myNodes.findNode(self.username, self.node_name)
        currentNode = self.nodes.findNode(self.node_name)
        
        if currentNode == False:
            raise NodeNotFound(self.node_name)

        dir = self.dir()

        node_shadowname = myNode['shadowname']

        files = self.filesKey.getAllFiles(self.username, self.node_name)

        result = {}

        for shadowname in files:
            file = files[shadowname]
            if file['paused'] or not file['progress'] in (0, 100):

                if shadowname == file['filename'] and shadowname in dir:
                    dirf = dir[shadowname]
                    pub = self.__share(currentNode['url'], node_shadowname, shadowname)
                else:
                    pub = "-"


                if file['paused']:
                    action = '[  ||| PAUSED ||| ]'
                else:
                    action = '[ >>> RUNNING >>> ]'

                file['action'] = action
                file['status'] = self.__status(file)


                if shadowname in dir:
                    dirf = dir[shadowname]
                    file['pub'] = pub
                    file['size'] = humanize.naturalsize(dirf['size'])
                else:
                    file['pub'] = '-'
                    file['size'] = '-'

                result[shadowname] = file

        return result

    def encrypt(self, filepath: str, shadowname: str):
        file = self.filesKey.getFile(self.username, self.node_name, shadowname)
        cryptor = CryptorMaker.make(self.node['cipher'])

        os.makedirs(os.getcwd() + '/_enc', 0o700, exist_ok=True)
        filename_out = os.getcwd() + '/_enc/' + shadowname
        
        bc = BlockCryptor(cryptor, bytes(self.node['key'], 'utf8'), self.output, self.block_size)

        # A sealed copy whose upload was interrupted: go on with that one, if the file is still the same.
        if os.path.exists(filename_out) and os.path.getmtime(filename_out) > os.path.getmtime(filepath):
            bc.check(filename_out)
            return filename_out, False

        self.output.line("Encrypting file from {} to {}".format(filepath, filename_out))
        bc.encrypt(filepath, filename_out)
        bc.check(filename_out)
        self.output.line ("")
        self.output.line (" *** ENCRYPTED *** ")

        return filename_out, True


    def decrypt(self, shadowname: str, path: str = ''):
        file = self.filesKey.getFile(self.username, self.node_name, shadowname)
        dir = self.dir()

        if shadowname in dir:
            cryptor = CryptorMaker.make(self.node['cipher'])            
            
            decr_path = os.getcwd() + '/_dec/'

            if path != '' and path[-1] != '/':
                path = path + '/'

            from_filename = decr_path + shadowname
            to_filename = path + os.path.basename(file['filename'])

            if os.path.exists(to_filename):
                raise NodeError("{} is already here. Move it or give another folder. The sealed copy stays in _dec".format(to_filename))
            
            bc = BlockCryptor(cryptor, bytes(self.node['key'], 'utf8'), self.output, self.block_size)

            self.output.line("Decrypting file from {} to {}".format(from_filename, to_filename))
            try:
                bc.decrypt(from_filename, to_filename)
            except Broken as e:
                os.remove(from_filename)
                raise NodeError("{}: {}. Nothing was kept".format(shadowname, e))
            self.output.line ("")
            self.output.line (" *** DECRYPTED *** ")
            
            os.remove(from_filename)

            return True
        else:
            return False

    def uploadEncryptString(self, data: str, file_shadowname: str):
        myNode = self.myNodes.findNode(self.username, self.node_name)
        currentNode = self.nodes.findNode(self.node_name)
        
        if currentNode == False:
            raise NodeNotFound(self.node_name)

        user_shadowname = myNode['shadowname']
        # print(self.username, self.node_name, myNode)

        url = currentNode['url'] + "/files/rewrite"

        result = self.auth.get_by_two_way_encryption(
            url, 
            'test', 
            currentNode['public'], 
            self.Users.getPrivateKey(), 
            user_shadowname, 
            {'filename': self.auth.encrypt(file_shadowname, currentNode['public'])})

        if result['result'] == 'error':
            raise NodeError(result['error'])
        else:
            if self.auth.verify_two_way_result(currentNode['verify'], result):

                fileinfo = json.loads(self.auth.decrypt_two_way_result(
                    result, 
                    self.Users.getPrivateKey()))

                cryptor = CryptorMaker.make(self.backupKey.getCipher())
                tc = TextCryptor(cryptor, bytes(self.backupKey.getKey(), 'utf8'))
                data = tc.encrypt(bytes(data, 'utf8'))

                url = currentNode['url'] + "/files/append/" + fileinfo['id']

                result = self.auth.post_data_by_auth_id(
                    data, 
                    url, 
                    self.Users.getPrivateKey(), 
                    currentNode['url'], 
                    currentNode['nonce'], 
                    self.Users.getUsername(), 
                    user_shadowname, 
                    self.Users.getNonce())

                if result['result'] == 'error':
                    raise NodeError(result['error'])

    # def downloadDecryptStringFromUrl(self, url: str) -> str:
    #     myNode = self.myNodes.findNode(self.username, self.node_name)
    #     currentNode = self.nodes.findNode(self.node_name)
        
    #     if currentNode == False:
    #         raise NodeNotFound(self.node_name)

    #     shadowname = myNode['shadowname']

    #     headers = {}

    #     responce = self.auth.get_responce_by_auth_id(
    #         url, 
    #         self.Users.getPrivateKey(), 
    #         currentNode['url'], 
    #         currentNode['nonce'], 
    #         self.Users.getUsername(), 
    #         shadowname, 
    #         self.Users.getNonce(), 
    #         headers)
        

    #     cryptor = CryptorMaker.make(self.backupKey.getCipher())
    #     tc = TextCryptor(cryptor, bytes(self.backupKey.getKey(), 'utf8'))
    #     data = tc.decrypt(responce.content)

    #     return  data.decode('utf-8')

    def downloadDecryptString(self, file_shadowname: str) -> str:
        myNode = self.myNodes.findNode(self.username, self.node_name)
        currentNode = self.nodes.findNode(self.node_name)    

        fileinfo = self.fileinfo(file_shadowname)

        url_dl = currentNode['url'] + "/files/download/" + fileinfo['id']
        
        if currentNode == False:
            raise NodeNotFound(self.node_name)

        shadowname = myNode['shadowname']

        headers = {}

        responce = self.auth.get_responce_by_auth_id(
            url_dl, 
            self.Users.getPrivateKey(), 
            currentNode['url'], 
            currentNode['nonce'], 
            self.Users.getUsername(), 
            shadowname, 
            self.Users.getNonce(), 
            headers)
        

        cryptor = CryptorMaker.make(self.backupKey.getCipher())
        tc = TextCryptor(cryptor, bytes(self.backupKey.getKey(), 'utf8'))
        try:
            data = tc.decrypt(responce.content)
        except (Broken, ValueError):
            raise NodeError("the list of your files on the node was altered or is sealed with another seed. Nothing was changed here")

        return  data.decode('utf-8')