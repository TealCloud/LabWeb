"""Render the shared Flask templates as a self-contained GitHub Pages demo."""

from pathlib import Path
from shutil import copyfile

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape


ROOT = Path(__file__).resolve().parent
PAGES = {'home': 'index.html', 'shared_storage': 'storage.html', 'gpu_usage': 'usage.html'}
ASSETS = (
    'css/bootstrap.min.css', 'css/bootstrap.min.css.map', 'css/site.css',
    'js/bootstrap.min.js', 'js/bootstrap.min.js.map',
)


def static_url_for(endpoint, *, filename=None):
    if endpoint == 'static':
        return f'static/{filename}'
    return PAGES[endpoint]


def demo_machine(nick, gpus, members=()):
    gpu_list = [
        {
            'card_no': index, 'card_name': name, 'temperature': temperature,
            'load': load, 'memory_used': used, 'memory_total': total,
            'using_user': users,
        }
        for index, (name, temperature, load, used, total, users) in enumerate(gpus)
    ]
    return {
        'nick': nick, 'gpu_list': gpu_list, 'total_gpu_num': len(gpu_list),
        'free_gpu_num': sum(gpu['memory_used'] < 1000 for gpu in gpu_list),
        'member_query_ok': bool(gpu_list), 'member_names': members,
    }


def build():
    members = [
        {'username': 'demo01', 'name': '示例成员甲', 'rank': 1, 'points': 2480},
        {'username': 'demo02', 'name': '示例成员乙', 'rank': 2, 'points': 1760},
        {'username': 'demo03', 'name': '示例成员丙', 'rank': 3, 'points': 940},
        {'username': 'demo04', 'name': '示例成员丁', 'rank': 4, 'points': 310},
    ]
    machine_list = [
        demo_machine('GPU Demo 01', [
            ('NVIDIA RTX 4090', 64, 82, 18340, 24564, 'demo01'),
            ('NVIDIA RTX 4090', 37, 0, 0, 24564, ''),
        ], ['示例成员甲', '示例成员乙']),
        demo_machine('GPU Demo 02', [
            ('NVIDIA L40S', 58, 61, 24320, 46068, 'demo02, demo03'),
            ('NVIDIA L40S', 35, 0, 0, 46068, ''),
        ], ['示例成员乙', '示例成员丙', '示例成员丁']),
        demo_machine('GPU Demo 03', []),
    ]
    environment = Environment(
        loader=FileSystemLoader(ROOT / 'templates'),
        autoescape=select_autoescape(('html',)),
        undefined=StrictUndefined,
    )
    environment.globals.update(url_for=static_url_for, preview=True)
    output = ROOT / 'docs'
    output.mkdir(exist_ok=True)
    (output / '.nojekyll').touch()

    pages = (
        ('home', 'home.html', {
            'active_page': 'gpu', 'member_count': len(members),
            'member_groups': [{'label': '示例分组', 'members': members}],
            'data': {
                'date_time': '2025-01-30 14:30', 'machine_list': machine_list,
                'total_machine_num': len(machine_list),
                'total_gpu_num': sum(machine['total_gpu_num'] for machine in machine_list),
            },
        }),
        ('shared_storage', 'storage.html', {
            'active_page': 'storage', 'upload_status': None, 'entries': [],
        }),
        ('gpu_usage', 'usage.html', {
            'active_page': 'history', 'incomplete': False, 'rankings': members,
            'period_start': '2025-01-01', 'period_end': '2025-01-30',
        }),
    )
    for endpoint, template, context in pages:
        rendered = environment.get_template(template).render(**context)
        (output / PAGES[endpoint]).write_text(f'{rendered}\n', encoding='utf-8')

    for filename in ASSETS:
        destination = output / 'static' / filename
        destination.parent.mkdir(parents=True, exist_ok=True)
        copyfile(ROOT / 'static' / filename, destination)


if __name__ == '__main__':
    build()
