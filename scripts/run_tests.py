#!/usr/bin/env python
"""
Run the project test suite (all batches).

    python scripts/run_tests.py                       # system check + every test in scripts/
    python scripts/run_tests.py scripts.test_batch1_accounts   # one module
    python scripts/run_tests.py -v 2                  # verbose
    python scripts/run_tests.py --check-migrations    # also verify migrations are up to date

Uses scripts/test_settings.py (SQLite in memory), so MySQL is not needed.
Exit code is non-zero if anything fails, so it can be used in CI.
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEST_SETTINGS = '--settings=scripts.test_settings'


def run(args):
    print('\n$ python manage.py ' + ' '.join(args), flush=True)
    return subprocess.call([sys.executable, 'manage.py', *args], cwd=ROOT)


def main():
    argv = sys.argv[1:]
    check_migrations = '--check-migrations' in argv
    argv = [a for a in argv if a != '--check-migrations']

    labels = [a for a in argv if not a.startswith('-') and not a.isdigit()]
    options = [a for a in argv if a not in labels]

    if run(['check', TEST_SETTINGS]) != 0:
        return 1

    if check_migrations:
        # Uses the real settings: fails if a model changed without a migration.
        if run(['makemigrations', '--check', '--dry-run']) != 0:
            print('\nModels and migrations are out of sync. Run: python manage.py makemigrations')
            return 1

    return run(['test', *(labels or ['scripts']), TEST_SETTINGS, '--noinput', *options])


if __name__ == '__main__':
    sys.exit(main())
