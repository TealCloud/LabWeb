from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import os

from config import CONFIGS
from .machine import Machine


# Limit concurrent SSH sessions to eight machines.
MAX_PARALLEL_MACHINES = 8


class Laboratory:

    def __init__(self) -> None:
        self.machine_list = []
        self.total_machine_num = 0
        self.free_gpu_num = 0
        self.total_gpu_num = 0
        self.date_time = ''

        self.load_machine()
        self.refresh()

    def to_json(self):
        machine_list = [it.to_json() for it in self.machine_list]
        return {
            'date_time': self.date_time,
            'total_machine_num': self.total_machine_num,
            'free_gpu_num': self.free_gpu_num,
            'total_gpu_num': self.total_gpu_num,
            'machine_list': machine_list,
        }

    def load_machine(self):
        for nick, config in CONFIGS.items():
            password_env = config.get('password_env')
            password = os.environ.get(password_env) if password_env else None
            self.machine_list.append(
                Machine(
                    nick,
                    config['ip'],
                    config['username'],
                    password,
                    port=config.get('port', 22),
                ))

        self.total_machine_num = len(self.machine_list)

    def refresh(self):
        self.free_gpu_num = 0
        self.total_gpu_num = 0

        if self.machine_list:
            worker_count = min(MAX_PARALLEL_MACHINES, len(self.machine_list))
            with ThreadPoolExecutor(max_workers=worker_count) as executor:
                list(executor.map(Machine.refresh, self.machine_list))

        self.free_gpu_num = sum(machine.free_gpu_num for machine in self.machine_list)
        self.total_gpu_num = sum(machine.total_gpu_num for machine in self.machine_list)
        
        self.date_time = datetime.now().replace(microsecond=0)
