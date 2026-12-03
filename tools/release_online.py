"""Release step: bring the local online server to the release being published (server/online/DEPLOY.md).

After `tools/release.py --publish` has published, when the online server runs on this machine: build the referee
package of the release build when the build did not leave one, install it, drop -allow-dev from the unit, write
~/online/min-version, restart the service and check the running server with tools/online/check_deploy.py. The
health monitor's maintenance file is held for the duration. On any failure the previous package, unit and minimum
version are put back and what is left to do by hand is printed.

Everything that touches the machine goes through `run` (argv -> None, raises on a non-zero exit) so tests use fakes.
Paths follow the environment: ONLINE_HOME (default ~/online), ONLINE_UNIT (the systemd user unit), ONLINE_SERVICE,
ONLINE_MAINTENANCE (the health monitor's maintenance file), ONLINE_STATUS_URL (release.py).
"""
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import urllib.parse
import urllib.request

LOOPBACK = ('127.0.0.1', 'localhost', '::1')


def settings(env=None):
    env = os.environ if env is None else env
    home = Path(env.get('ONLINE_HOME') or Path.home() / 'online')
    return dict(
        home=home,
        server=home / 'bin/online-server',
        referee=home / 'referee',
        previous=home / 'referee.previous',
        min_version=home / 'min-version',
        unit=Path(env.get('ONLINE_UNIT') or Path.home() / '.config/systemd/user/online-battles.service'),
        service=env.get('ONLINE_SERVICE') or 'online-battles',
        maintenance=Path(env.get('ONLINE_MAINTENANCE') or Path.home() / '.local/state/health-monitor/maintenance'))


def server_is_local(url, opener=urllib.request.urlopen):
    """True when URL is a loopback address and something answers there."""
    host = urllib.parse.urlsplit(url).hostname or ''
    if host not in LOOPBACK:
        return False
    try:
        with opener(url, timeout=3):
            return True
    except Exception:
        return False


def drop_allow_dev(text):
    """The unit without -allow-dev (idempotent); continuation lines keep their shape."""
    return re.sub(r'[ \t]+-allow-dev(?=\s|$)', '', text)


def install(version, package, check, run, cfg=None, log=print):
    """Install PACKAGE (a referee package folder) and require VERSION. CHECK is the argv that verifies the running
    server. Raises RuntimeError after restoring what it changed."""
    cfg = cfg or settings()
    unit, service = cfg['unit'], cfg['service']
    old_unit = unit.read_text() if unit.is_file() else None
    old_min = cfg['min_version'].read_text() if cfg['min_version'].is_file() else None
    installed = restarted = False
    maintenance = cfg['maintenance']
    maintenance.parent.mkdir(parents=True, exist_ok=True)
    maintenance.touch()
    try:
        try:
            run([cfg['server'], '-install', package, '-referee-dir', cfg['referee']])
            installed = True
            if old_unit is not None and drop_allow_dev(old_unit) != old_unit:
                unit.write_text(drop_allow_dev(old_unit))
            run(['systemctl', '--user', 'daemon-reload'])
            cfg['min_version'].write_text(version + '\n')
            restarted = True
            run(['systemctl', '--user', 'restart', service])
            run(check)
        except BaseException as e:
            log('\n' + '!' * 78 + f'\n!! ONLINE SERVER UPDATE FAILED: {e}')
            rollback(cfg, old_unit, old_min, installed, restarted, run, log)
            raise RuntimeError(f'online server update failed: {e}') from e
    finally:
        maintenance.unlink(missing_ok=True)


def rollback(cfg, old_unit, old_min, installed, restarted, run, log=print):
    todo = []
    try:
        if installed and cfg['previous'].is_dir():
            shutil.rmtree(cfg['referee'], ignore_errors=True)
            cfg['previous'].rename(cfg['referee'])
            log('!! previous referee package restored')
        elif installed:
            todo.append('the previous referee package is missing: build and -install the package of the running game')
        if old_unit is not None:
            cfg['unit'].write_text(old_unit)
        if old_min is not None:
            cfg['min_version'].write_text(old_min)
        run(['systemctl', '--user', 'daemon-reload'])
        if restarted:
            run(['systemctl', '--user', 'restart', cfg['service']])
    except BaseException as e:
        todo.append(f'restore failed ({e}): check {cfg["referee"]}, {cfg["unit"]}, {cfg["min_version"]}')
    log('!! the published release is NOT served by the online server. By hand, on this machine:')
    for line in todo + [
            f'{cfg["server"]} -install PKG -referee-dir {cfg["referee"]}   (PKG: build/NAME-online of the release)',
            f'remove -allow-dev from {cfg["unit"]}; systemctl --user daemon-reload',
            'write the release version to ' + str(cfg['min_version']),
            f'systemctl --user restart {cfg["service"]}',
            'tools/online/check_deploy.py --url ... --version VERSION']:
        log('!!   ' + line)
    log('!' * 78)


def run_argv(argv):
    argv = [str(x) for x in argv]
    print(shlex.join(argv), flush=True)
    subprocess.run(argv, check=True)


def kits_argv(py, build, tree, pkg, runs, jobs, arenas_file):
    """make_kits.py on the release build's disc and executable (as tools/dev does for its builds)."""
    arenas = [x for x in (l.split('#')[0].strip() for l in Path(arenas_file).read_text().splitlines()) if x]
    return [py, 'tools/online/make_kits.py', str(build) + '.cue', '--exe', build / 'exe/SLUS_010.32',
            '--decomp', tree, '--out', pkg, '--runs', runs, '--jobs', str(max(2, jobs)), *arenas]
