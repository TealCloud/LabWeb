import re

from .members import MEMBERS
from .ssh_client import SSHClient


IGNORED_GPU_USERS = frozenset({'gdm', 'nvidia', 'root'})


def parse_gpu_users(raw_users):
    """Extract distinct account names from gpustat's process list."""
    names = re.findall(r'([A-Za-z_][A-Za-z0-9_.-]*)\s*\([^)]*\)', raw_users)
    if not names:
        names = [
            part.strip("'")
            for part in re.split(r'[\s,]+', raw_users)
            if part.strip("'")
        ]
    return tuple(
        name for name in dict.fromkeys(names)
        if name not in IGNORED_GPU_USERS
    )


def match_machine_members(passwd_output):
    accounts = {
        line.partition(':')[0]
        for line in passwd_output.splitlines()
        if ':' in line
    }
    return [
        member['name']
        for member in MEMBERS
        if member['username'] in accounts
    ]


class GPU:
    card_no = 0
    card_name = ''
    temperature = 0
    load = 0  # %
    memory_used = 0
    memory_total = 0
    using_user = ''
    using_users = ()

    def to_json(self):
        return {
            'card_no': self.card_no,
            'card_name': self.card_name,
            'temperature': self.temperature,
            'load': self.load,
            'memory_used': self.memory_used,
            'memory_total': self.memory_total,
            'using_user': self.using_user,
            'using_users': self.using_users,
        }
        

class Machine:

    def __init__(self, nick, ip, user, password, port=22):
        self.nick = nick
        self.machine_name = ''
        self.free_gpu_num = 0
        self.total_gpu_num = 0
        self.gpu_list = []
        self.member_names = []
        self.member_query_ok = False

        self.ssh_client = SSHClient(self.nick, ip, user, password, port=port)

    def to_json(self):
        gpu_list = [it.to_json() for it in self.gpu_list]
        return {
            "nick": self.nick,
            "machine_name": self.machine_name,
            "free_gpu_num": self.free_gpu_num,
            "total_gpu_num": self.total_gpu_num,
            "gpu_list": gpu_list,
            "member_names": self.member_names,
            "member_query_ok": self.member_query_ok,
        }

    def refresh(self):
        self.member_names = []
        self.member_query_ok = False
        try:
            out = self.ssh_client.execute('gpustat')
            lines = out.split('\\n')

            self.machine_name = lines[0].split()[0][2:]
            free_gpu = 0
            temp_list = []
            for i, line in enumerate(lines[1:-1]):
                words = line.split('|')

                gpuinfo = GPU()
                gpuinfo.card_no = i
                gpuinfo.card_name = words[0][4:].strip()
                gpuinfo.temperature = int(words[1].strip().split(',')[0].strip().split('\'')[0][:2])
                gpuinfo.load = int(words[1].strip().split(',')[1].strip().split()[0])
                raw_memory_used = int(words[2].strip().split('/')[0].strip())
                gpuinfo.memory_used = raw_memory_used if raw_memory_used > 1000 else 0
                gpuinfo.memory_total = int(words[2].strip().split('/')[1].strip().split()[0])
                if gpuinfo.memory_used > 1000:
                    gpuinfo.using_users = parse_gpu_users(words[3])
                    gpuinfo.using_user = ', '.join(gpuinfo.using_users)
                
                free_gpu += gpuinfo.memory_used < 1000
                temp_list.append(gpuinfo)

            self.gpu_list = temp_list
            self.free_gpu_num = free_gpu
            self.total_gpu_num = len(self.gpu_list)
            
        except Exception:
            self.gpu_list = []
            self.free_gpu_num = 0
            self.total_gpu_num = 0

        if self.ssh_client.is_connected:
            try:
                passwd_output = self.ssh_client.execute('getent passwd', as_text=True)
                if passwd_output:
                    self.member_names = match_machine_members(passwd_output)
                    self.member_query_ok = True
            except Exception as error:
                print('读取%s用户失败: %s: %s' %
                      (self.nick, type(error).__name__, error))
