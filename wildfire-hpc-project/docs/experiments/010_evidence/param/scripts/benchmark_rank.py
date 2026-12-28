#!/usr/bin/env python3

"""Measure Linux peak RSS without external GNU time."""

import os
import sys
from pathlib import Path

if len(sys.argv) < 3:
    raise RuntimeError("Missing benchmark arguments")

directory = Path(sys.argv[1])

rank = int(os.environ["OMPI_COMM_WORLD_RANK"])

command = sys.argv[2:]

pid = os.fork()

if pid == 0:
    try:
        os.execvp(command[0], command)
    except OSError as error:
        print(str(error), file=sys.stderr)
        os._exit(127)

_, status, usage = os.wait4(pid, 0)

peak_rss = int(usage.ru_maxrss)

if peak_rss <= 0:
    raise RuntimeError("Invalid peak RSS measurement")

output = directory / "rank_{}.rss_kib".format(rank)

with output.open("x") as stream:
    stream.write("{}\n".format(peak_rss))

if os.WIFEXITED(status):
    sys.exit(os.WEXITSTATUS(status))

if os.WIFSIGNALED(status):
    sys.exit(128 + os.WTERMSIG(status))

sys.exit(1)
