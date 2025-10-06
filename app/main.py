import socket
import threading
from typing import Dict, Optional
import argparse
import sys
import os
import time

class RESPParser:
    @staticmethod
    def parse(data: bytes) -> list[str]:
        lines = data.decode("utf-8").split("\r\n")
        result = []

        for index, line in enumerate(lines):
            if line.startswith("$") and index < len(lines) - 1:
                result.append(lines[index + 1])

        return result


class CommandHandler:
    def __init__(self, dir_val,db_filename):
        self.kv_store: dict[str, tuple] = {}
        self.config = {
            "dir": dir_val,
            "db_filename": db_filename
        }
        self.import_rdb()

    def import_rdb(self):
        path = os.path.join(self.config["dir"], self.config["db_filename"])

        if not os.path.exists(path):
            print(f"[INFO] No RDB file found at {path}")
            return

        try:
            with open(path, "rb") as f:
                header = f.read(9)
                if not header.startswith(b"REDIS"):
                    print("[ERROR] Invalid RDB header")
                    return

                print(f"[INFO] RDB header: {header}")
                print(f"[DEBUG] Cursor after header: {f.tell()}")
                print(f"[DEBUG] File size: {os.path.getsize(path)}")

                expiretime = None

                while True:
                    s = f.read(1)
                    if not s:
                        print("[DEBUG] Unexpected end of file")
                        break
                
                    if s == b'\xFF':
                        print("[DEBUG] EOF marker found")
                        break
                    if s == b'\xFC':
                        raw = f.read(8)
                        expiretime = int.from_bytes(raw,"little",signed=False)
                        print("[DEBUG] expiry_ms - ",expiretime)
                    elif s == b'\xFD':
                        raw = f.read(4)
                        expiretime = int.from_bytes(raw, "little", signed=False) * 1000
                        print(f"[DEBUG]  expiry time: {expiretime}")
                    if s == b'\x00':
                            keylen_raw = f.read(1)
                            
                            keylen = keylen_raw[0]

                            if keylen in (0xFA, 0xFB, 0xFE, 0xFF):
                                print(f"[DEBUG] Skipping control byte after 0x00: {hex(keylen)}")
                                continue

                            if keylen == 0:
                                f.seek(-1,1)
                                continue

                            if keylen > 0:
                                print(keylen)
                                key = f.read(keylen).decode("utf-8",errors="replace")
                                print(key)
                                vallen_raw = f.read(1)
                                
                                if not vallen_raw:
                                    print("[DEBUG] Unexpected EOF reading value length")
                                    break
                                vallen = vallen_raw[0] 
                                print(vallen)
                                value = f.read(vallen).decode("utf-8", errors="replace")

                                print(f"[DEBUG] Loaded key: {key} = {value}")
                                if expiretime is not None:
                                    self.kv_store[key] = (value,expiretime)
                                else:
                                    self.kv_store[key] = (value,None)
                            else:
                                continue


        except Exception as e:
            print(f"[ERROR] Exception while reading RDB: {e}")



    def handle_command(self, commands: list[str]) -> str:
        if not commands:
            return "-ERR empty command\r\n"

        cmd = commands[0].lower()

        if cmd == "ping":
            return "+PONG\r\n"
        
        elif cmd == "config" and commands[1].lower() == "get":
            param = commands[2].lower()
            if param in self.config:
                value = self.config[param]
                return ( "*2\r\n"
                        f"${len(param)}\r\n{param}\r\n"
                        f"${len(value)}\r\n{value}\r\n")
            else:
                return "*0\r\n"
            
        elif cmd == "echo" and len(commands) >= 2:
            word = commands[1]
            return f"${len(word)}\r\n{word}\r\n"

        elif cmd == "set" and len(commands) >= 3:
            return self._handle_set(commands)

        elif cmd == "get" and len(commands) >= 2:
            key = commands[1]
            entry = self.kv_store.get(key)
            if entry is None:
                return "$-1\r\n"
            
            value, expiretime = entry

            if expiretime is not None and time.time() * 1000 > expiretime:
                self.kv_store.pop(key, None)
                return "$-1\r\n"
                
            else:
                return f"${len(value)}\r\n{value}\r\n"
            
        elif cmd == "keys" and len(commands) >= 2 and commands[1] == "*":
            keys = list(self.kv_store.keys())
            resp = f"*{len(keys)}\r\n"
            for k in keys:
                resp += f"${len(k)}\r\n{k}\r\n"
            return resp    

        return "-ERR unknown command\r\n"

    def _handle_set(self, commands: list[str]) -> str:
        key = commands[1]
        value = commands[2]
        expiretime = None
        self.kv_store[key] = (value, expiretime)
        if len(commands) >= 5 and commands[3].lower() == "px":
            try:
                exp_ms = int(commands[4])
                threading.Timer(exp_ms / 1000.0, lambda: self.kv_store.pop(key, None)).start()
            except ValueError:
                return "-ERR PX value must be integer\r\n"
        return "+OK\r\n"


class RedisClientHandler(threading.Thread):
    def __init__(self, client_socket: socket.socket, handler: CommandHandler):
        super().__init__()
        self.client = client_socket
        self.handler = handler
        self.buffer_size = 4096

    def run(self):
        try:
            while True:
                data = self.client.recv(self.buffer_size)
                if not data:
                    break
                commands = RESPParser.parse(data)
                response = self.handler.handle_command(commands)
                self.client.sendall(response.encode("utf-8"))
        finally:
            self.client.close()


class RedisServer:
    def __init__(self, dir_value, db_filename, host="localhost", port=6379,):
        self.host = host
        self.port = port
        self.server_socket: Optional[socket.socket] = None
        self.handler = CommandHandler(dir_value,db_filename)

    def start(self):
        print(f"Starting Redis-like server on {self.host}:{self.port}...")
        self.server_socket = socket.create_server((self.host, self.port))
        while True:
            client_socket, _ = self.server_socket.accept()
            client_thread = RedisClientHandler(client_socket, self.handler)
            client_thread.start()


if __name__ == "__main__":

    parser = argparse.ArgumentParser()
    parser.add_argument("--dir",default="/tmp")
    parser.add_argument("--dbfilename", default="dump.rdb")
    args = parser.parse_args()

    server = RedisServer(dir_value= args.dir,
        db_filename= args.dbfilename)
    server.start()
