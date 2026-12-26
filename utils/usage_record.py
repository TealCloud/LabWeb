"""Daily GPU usage scores, stored as UTF-8 date-named text files."""

import logging
import os
import tempfile
import threading
from datetime import date, timedelta
from pathlib import Path

from .members import MEMBERS, MEMBER_USERNAMES

LOG = logging.getLogger(__name__)
DAYS_TO_KEEP = 30
POINTS_PER_GPU = 10


class UsageRecorder:
    def __init__(self, root):
        self.root = Path(root)
        self._lock = threading.Lock()

    def _daily_path(self, day):
        return self.root / f'{day.isoformat()}.txt'

    def _read_day(self, day):
        scores = {username: 0 for username in MEMBER_USERNAMES}
        path = self._daily_path(day)
        if not path.exists():
            return scores

        seen = set()
        for line_number, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
            if not line:
                continue
            parts = line.split('\t')
            if len(parts) != 2:
                raise ValueError(f'{path}:{line_number}: invalid score line')
            username, raw_score = parts
            if username not in MEMBER_USERNAMES:
                continue
            if username in seen:
                raise ValueError(f'{path}:{line_number}: duplicate member')
            try:
                points = int(raw_score)
            except ValueError as error:
                raise ValueError(f'{path}:{line_number}: invalid score') from error
            if points < 0:
                raise ValueError(f'{path}:{line_number}: negative score')
            scores[username] = points
            seen.add(username)
        return scores

    def _write_day(self, day, scores):
        temporary_path = None
        try:
            with tempfile.NamedTemporaryFile(
                mode='w', encoding='utf-8', newline='\n', dir=self.root,
                prefix=f'.{day.isoformat()}.', suffix='.tmp', delete=False,
            ) as temporary:
                temporary_path = Path(temporary.name)
                for username in sorted(MEMBER_USERNAMES):
                    temporary.write(f'{username}\t{scores[username]}\n')
            os.replace(temporary_path, self._daily_path(day))
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)

    def _prune(self, today):
        oldest = today - timedelta(days=DAYS_TO_KEEP - 1)
        for path in self.root.glob('*.txt'):
            try:
                record_day = date.fromisoformat(path.stem)
            except ValueError:
                continue
            if record_day < oldest or record_day > today:
                path.unlink()

    def record_sample(self, machines, today=None):
        """Add ten points per occupied GPU and distinct listed member."""
        today = today or date.today()
        increments = {username: 0 for username in MEMBER_USERNAMES}
        for machine in machines:
            for gpu in machine.gpu_list:
                if gpu.memory_used <= 1000:
                    continue
                for username in set(gpu.using_users):
                    if username in MEMBER_USERNAMES:
                        increments[username] += POINTS_PER_GPU

        with self._lock:
            self.root.mkdir(parents=True, exist_ok=True)
            scores = self._read_day(today)
            for username, points in increments.items():
                scores[username] += points
            self._write_day(today, scores)
            self._prune(today)

    def ranking(self, today=None):
        """Return every current member and whether a daily file was unreadable."""
        today = today or date.today()
        totals = {username: 0 for username in MEMBER_USERNAMES}
        incomplete = False
        with self._lock:
            for offset in range(DAYS_TO_KEEP):
                day = today - timedelta(days=offset)
                try:
                    daily = self._read_day(day)
                except (OSError, UnicodeError, ValueError):
                    LOG.exception('Cannot read GPU usage record for %s', day)
                    incomplete = True
                    continue
                for username, points in daily.items():
                    totals[username] += points

        rows = [
            {'username': member['username'], 'name': member['name'],
             'points': totals[member['username']]}
            for member in MEMBERS
        ]
        rows.sort(key=lambda row: (-row['points'], row['username']))
        for rank, row in enumerate(rows, 1):
            row['rank'] = rank
        return rows, incomplete
