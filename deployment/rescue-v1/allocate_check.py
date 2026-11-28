import os
import socket
import subprocess


def allocated_node():
    hosts = os.environ.get('SLURM_JOB_NODELIST', '')
    if not hosts or not os.environ.get('SLURM_JOB_ID','').isdigit():
        return False
    names = subprocess.check_output(['scontrol','show','hostnames',hosts],text=True).split()
    return socket.gethostname().split('.')[0] in {n.split('.')[0] for n in names}


if __name__ == '__main__' and not allocated_node():
    raise SystemExit('Run on a node allocated to this Slurm job.')
