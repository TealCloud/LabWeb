import json
import os
from pathlib import Path


DEFAULT_CONFIG_PATH = Path(__file__).with_name('config.local.json')
config_path = Path(os.environ.get('LABGPU_CONFIG', DEFAULT_CONFIG_PATH))

if 'LABGPU_CONFIG' in os.environ or config_path.is_file():
    with config_path.open(encoding='utf-8') as config_file:
        local_config = json.load(config_file)
else:
    local_config = {}

CONFIGS = local_config.get('machines', {})
MEMBER_GROUPS = local_config.get('member_groups', [])
