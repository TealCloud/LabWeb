import os
from datetime import date, datetime, timedelta
from pathlib import Path, PurePosixPath
import threading
import time
from flask import Flask, abort, redirect, render_template, request, send_file, url_for

from utils import Laboratory
from utils.members import MEMBER_GROUPS, MEMBERS
from utils.usage_record import UsageRecorder

app = Flask(
    __name__,
    static_folder='static',
)
app.config['TEMPLATES_AUTO_RELOAD'] = True
PROJECT_ROOT = Path(__file__).resolve().parent
SHARE_STORAGE_ROOT = Path(os.environ.get('LABGPU_STORAGE_DIR', PROJECT_ROOT / 'share_storage'))
USAGE_RECORD_ROOT = Path(os.environ.get('LABGPU_USAGE_RECORD_DIR', PROJECT_ROOT / 'usage_record'))
SHARE_STORAGE_ROOT.mkdir(parents=True, exist_ok=True)
usage_recorder = UsageRecorder(USAGE_RECORD_ROOT)
labinfo = Laboratory()


def record_current_usage():
    if not MEMBERS:
        return
    try:
        usage_recorder.record_sample(labinfo.machine_list)
    except Exception:
        app.logger.exception('Failed to write GPU usage record')


record_current_usage()


def _resolve_shared_path(requested_path):
    root = SHARE_STORAGE_ROOT.resolve()
    try:
        target = (root / requested_path).resolve(strict=True)
    except (OSError, RuntimeError, ValueError):
        abort(404)

    if target != root and root not in target.parents:
        abort(404)
    return root, target


def auto_update():
    while True:
        time.sleep(600)
        try:
            labinfo.refresh()
        except Exception:
            app.logger.exception('Failed to refresh GPU information')
            continue
        record_current_usage()


@app.get('/gpu')
def home():
    data = labinfo.to_json()
    return render_template(
        'home.html', data=data, active_page='gpu',
        member_groups=MEMBER_GROUPS, member_count=len(MEMBERS),
    )


@app.get('/storage')
def shared_storage():
    root, current_dir = _resolve_shared_path(request.args.get('path', ''))
    if not current_dir.is_dir():
        abort(404)

    current_path = current_dir.relative_to(root).as_posix()
    if current_path == '.':
        current_path = ''

    parts = PurePosixPath(current_path).parts
    breadcrumbs = [{'name': 'share_storage', 'path': ''}]
    accumulated = []
    for part in parts:
        accumulated.append(part)
        breadcrumbs.append({'name': part, 'path': '/'.join(accumulated)})

    entries = []
    try:
        for entry in current_dir.iterdir():
            try:
                resolved_entry = entry.resolve(strict=True)
                if resolved_entry != root and root not in resolved_entry.parents:
                    continue
                entry_stat = resolved_entry.stat()
            except (OSError, RuntimeError, ValueError):
                continue

            is_dir = resolved_entry.is_dir()
            relative_path = entry.relative_to(root).as_posix()
            size = entry_stat.st_size
            if is_dir:
                size_text = '—'
            elif size < 1024:
                size_text = f'{size} B'
            elif size < 1024 ** 2:
                size_text = f'{size / 1024:.1f} KB'
            elif size < 1024 ** 3:
                size_text = f'{size / (1024 ** 2):.1f} MB'
            else:
                size_text = f'{size / (1024 ** 3):.1f} GB'

            entries.append({
                'name': entry.name,
                'path': relative_path,
                'is_dir': is_dir,
                'size': size_text,
                'modified': datetime.fromtimestamp(entry_stat.st_mtime).strftime('%Y-%m-%d %H:%M:%S'),
                'modified_at': entry_stat.st_mtime,
            })
    except OSError:
        abort(403)

    entries.sort(key=lambda item: (-item['modified_at'], item['name'].casefold()))
    parent_path = None
    if current_path:
        parent = PurePosixPath(current_path).parent.as_posix()
        parent_path = '' if parent == '.' else parent

    return render_template(
        'storage.html',
        active_page='storage',
        breadcrumbs=breadcrumbs,
        current_path=current_path,
        parent_path=parent_path,
        entries=entries,
        upload_status=request.args.get('upload'),
    )


@app.get('/storage/download')
def download_shared_file():
    root, file_path = _resolve_shared_path(request.args.get('path', ''))
    if file_path == root or not file_path.is_file():
        abort(404)

    return send_file(file_path, as_attachment=True, download_name=file_path.name)


@app.post('/storage/upload')
def upload_shared_file():
    root, current_dir = _resolve_shared_path(request.args.get('path', ''))
    if not current_dir.is_dir():
        abort(404)

    current_path = current_dir.relative_to(root).as_posix()
    if current_path == '.':
        current_path = ''

    uploaded_file = request.files.get('file')
    if uploaded_file is None or not uploaded_file.filename:
        status = 'invalid'
    else:
        filename = uploaded_file.filename.replace('\\', '/').rsplit('/', 1)[-1]
        if filename in ('', '.', '..') or '\x00' in filename:
            status = 'invalid'
        else:
            destination = current_dir / filename
            created = False
            try:
                with destination.open('xb') as target:
                    created = True
                    uploaded_file.save(target)
            except FileExistsError:
                status = 'exists'
            except OSError:
                if created:
                    destination.unlink(missing_ok=True)
                status = 'failed'
            except Exception:
                if created:
                    destination.unlink(missing_ok=True)
                raise
            else:
                status = 'ok'
                directory = current_dir
                while True:
                    try:
                        os.utime(directory, None)
                    except OSError:
                        app.logger.exception('Failed to update storage directory time: %s', directory)
                    if directory == root:
                        break
                    directory = directory.parent

    return redirect(url_for('shared_storage', path=current_path, upload=status), code=303)


@app.get('/usage')
def gpu_usage():
    today = date.today()
    rankings, incomplete = usage_recorder.ranking(today)
    return render_template(
        'usage.html',
        active_page='history',
        rankings=rankings,
        incomplete=incomplete,
        period_start=today - timedelta(days=29),
        period_end=today,
    )


if __name__ == '__main__':
    update_thread = threading.Thread(target=auto_update, daemon=True)
    update_thread.start()

    app.run(
        host=os.environ.get('LABGPU_HOST', '127.0.0.1'),
        port=int(os.environ.get('LABGPU_PORT', 8888)),
    )
