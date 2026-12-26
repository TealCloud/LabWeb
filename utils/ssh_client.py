# -*- coding: UTF-8 -*-
import paramiko


class SSHClient(object):

    def __init__(self, nick, ip, username, password, port=22, timeout=5, command_timeout=20):
        self.nick = nick
        self.ip = ip
        self.port = port
        self.username = username
        self.password = password
        self.timeout = timeout
        self.command_timeout = command_timeout
        self.connection = paramiko.SSHClient()
        self.connection.load_system_host_keys()
        self.is_connected = False

    def connect(self):
        try:
            self.connection.connect(self.ip,
                                    port=self.port,
                                    username=self.username,
                                    password=self.password,
                                    allow_agent=True,
                                    timeout=self.timeout,
                                    banner_timeout=self.timeout,
                                    auth_timeout=self.timeout,
                                    channel_timeout=self.timeout)
            print('连接%s成功' % self.nick)
            self.is_connected = True
        except Exception as e:
            print('连接%s失败: %s: %s' % (self.nick, type(e).__name__, e))
            self.is_connected = False
            self.connection.close()
            raise

    def close(self):
        self.connection.close()

    def execute(self, cmd, as_text=False) -> str:
        if not self.is_connected:
            try:
                self.connect()
            except Exception:
                return None

        try:
            _, stdout, _ = self.connection.exec_command(cmd, timeout=self.command_timeout)
            output = stdout.read()
            return output.decode('utf-8', errors='replace') if as_text else str(output)
        except Exception as e:
            print('执行%s上的%s失败: %s: %s' %
                  (self.nick, cmd, type(e).__name__, e))
            self.is_connected = False
            self.connection.close()
            return None
