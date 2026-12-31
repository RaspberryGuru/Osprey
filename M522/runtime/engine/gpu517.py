"""Container-aware RAM checks. Keep the old module name for shared test fixtures."""
from pathlib import Path
def metrics():
    # No NVIDIA tools in the CPU container. Host available memory is sampled separately.
    return [None]*4

def _ram_mib(proc=Path('/proc'), cg=Path('/sys/fs/cgroup')):
    """MiB available subject to the guest and any finite ancestor cgroup limits.
    Credit at most half of inactive clean files. Keep the OS availability limit.
    """
    try:
        line = next(s for s in (proc/'meminfo').read_text().splitlines()
                    if s.startswith('MemAvailable:'))
        available = int(line.split()[1]) * 1024
        roots = [(cg, 2, ''), (cg/'memory', 1, ''), (cg, 1, '')]
        if (proc/'self/cgroup').exists():
            for s in (proc/'self/cgroup').read_text().splitlines():
                _, ctrl, path = s.split(':', 2)
                if not ctrl:
                    roots.append((cg, 2, path))
                elif 'memory' in ctrl.split(','):
                    roots.extend(((cg/'memory', 1, path), (cg, 1, path)))
        seen = set()
        for root, ver, path in roots:
            parts = Path(path.lstrip('/')).parts
            if '..' in parts:  # cgroup namespaces may expose only the mount root
                continue
            for i in range(len(parts)+1):
                directory = root.joinpath(*parts[:i])
                if (directory, ver) in seen:
                    continue
                seen.add((directory, ver))
                cap = directory / ('memory.max' if ver == 2 else 'memory.limit_in_bytes')
                if not cap.is_file():
                    continue
                limit = cap.read_text().strip()
                if limit == 'max':
                    continue
                used = directory / ('memory.current' if ver == 2 else 'memory.usage_in_bytes')
                slack=int(limit)-int(used.read_text())
                if ver==2:
                    try:
                        stat={k:int(v) for k,v in (s.split() for s in (directory/'memory.stat').read_text().splitlines())}
                        clean=stat['inactive_file']-stat['file_dirty']-stat['file_writeback']
                        slack+=max(0,clean)//2
                    except (OSError,ValueError,KeyError):pass
                available = min(available,slack)
        return max(0, available) / (1024**2)
    except (OSError, ValueError, StopIteration, IndexError):
        return None
