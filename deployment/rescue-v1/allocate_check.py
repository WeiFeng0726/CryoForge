import os
import re
import socket
import subprocess


def allocated_node():
    hosts = os.environ.get('SLURM_JOB_NODELIST', '')
    if not hosts or not os.environ.get('SLURM_JOB_ID','').isdigit():
        return False
    names = subprocess.check_output(['scontrol','show','hostnames',hosts],text=True).split()
    return socket.gethostname().split('.')[0] in {n.split('.')[0] for n in names}


def worker_id():
    local = os.environ.get('CF_LOCAL_RUN_ID')
    if local is not None:
        if (re.fullmatch(r'local-[0-9a-f]{12}', local) and not os.environ.get('SLURM_JOB_ID')
                and not os.environ.get('SLURM_JOB_NODELIST')):
            return local
        raise ValueError('Invalid standalone context; do not mix local mode with Slurm.')
    if allocated_node():
        return os.environ['SLURM_JOB_ID']
    raise ValueError('Use the standalone launcher or run on an allocated Slurm worker.')


def tutorial_worker():
    try:
        worker_id()
        return True
    except (OSError, ValueError, subprocess.CalledProcessError):
        return False


if __name__ == '__main__':
    try:
        print(worker_id())
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        raise SystemExit(str(exc))
