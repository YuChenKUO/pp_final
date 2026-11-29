"""Per-trial interference monitoring on shared machines (Linux, standard library only).

CPU: the solver's own CPU time (getrusage of reaped children) and the busy time of the assigned
cores (/proc/stat). Busy time not explained by the solver is foreign load: other users' work on
the cores this trial was pinned to. The SMT siblings of the assigned cores (hyper-threads on the
same physical cores that the solver may not use) are measured too: load there takes execution
units from the solver although its own cores look clean.

GPU: long-lived `nvidia-smi -lms` samplers write utilisation, memory, power, SM clock and the
compute processes on the selected GPU. A compute process that is not one of the trial's own
solver processes is foreign. Samplers are separate processes, so a hung nvidia-smi never blocks
the trial; their own CPU time is read before they are stopped and excluded from the solver's.

Every trial is judged clean, interference, or unknown. Unknown means the evidence is missing or
ambiguous (window too short to measure, a sampler that died or wrote nothing, compute PIDs that
cannot be matched to the solver because of a PID namespace) and is never reported as clean.
"""

import os
import re
import resource
import signal
import statistics
import subprocess
import time
from pathlib import Path

TICK = os.sysconf("SC_CLK_TCK")
GPU_FIELDS = ["timestamp", "utilization.gpu", "memory.used", "power.draw", "clocks.sm", "temperature.gpu"]
MIN_WINDOW = 1.0  # seconds; /proc/stat counts 10 ms ticks, so shorter windows are too coarse
MIN_COVERAGE = 0.5  # fraction of expected GPU samples needed to judge a trial
MIN_SAMPLE_INTERVAL = 0.1  # seconds; nvidia-smi -lms does not sample faster than 100 ms


def stop_process(process, grace=2.0):
    """SIGKILL a process group and reap it, but never block on a process stuck in the driver
    (uninterruptible sleep, as a hung nvidia-smi is). Returns whether it was reaped."""
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    try:
        process.wait(timeout=grace)
        return True
    except subprocess.TimeoutExpired:
        return False


def query(command, timeout=5.0):
    """stdout of a short command, or None on failure or timeout (without waiting on a hung one)."""
    try:
        process = subprocess.Popen(
            command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, start_new_session=True
        )
    except OSError:
        return None
    try:
        out, _ = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        stop_process(process, grace=0.5)
        process.stdout.close()
        return None
    return out.strip() if process.returncode == 0 else None


def cpu_busy_seconds(cpus):
    """Busy (non-idle, non-iowait) seconds per CPU since boot, for the given CPU ids."""
    busy = {}
    for line in Path("/proc/stat").read_text().splitlines():
        m = re.match(r"cpu(\d+) (.*)", line)
        if m and int(m.group(1)) in cpus:
            user, nice, system, _idle, _iowait, irq, softirq, steal = map(int, m.group(2).split()[:8])
            busy[int(m.group(1))] = (user + nice + system + irq + softirq + steal) / TICK
    return busy


def children_cpu_seconds():
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return usage.ru_utime + usage.ru_stime


def self_cpu_seconds():
    usage = resource.getrusage(resource.RUSAGE_SELF)
    return usage.ru_utime + usage.ru_stime


def process_cpu_seconds(pid):
    """utime + stime of a live process, or 0 when it is gone."""
    try:
        fields = Path(f"/proc/{pid}/stat").read_text().rsplit(") ", 1)[1].split()
    except (OSError, IndexError):
        return 0.0
    return (int(fields[11]) + int(fields[12])) / TICK


def thread_siblings(cpu):
    """CPU ids sharing a physical core with `cpu` (including itself); {cpu} when unknown."""
    path = Path(f"/sys/devices/system/cpu/cpu{cpu}/topology/thread_siblings_list")
    try:
        text = path.read_text().strip()
    except OSError:
        return {cpu}
    siblings = set()
    for part in text.split(","):
        lo, _, hi = part.partition("-")
        siblings.update(range(int(lo), int(hi or lo) + 1))
    return siblings | {cpu}


def spread_cpus(allowed, n):
    """n of the allowed CPUs, one per physical core first (the lowest id of each core); SMT
    siblings are used only when there are fewer free physical cores than n."""
    first, rest, seen = [], [], set()
    for cpu in sorted(allowed):
        core = frozenset(thread_siblings(cpu))
        (rest if core in seen else first).append(cpu)
        seen.add(core)
    return (first + rest)[:n]


def smt_siblings(cpus):
    """Pairs of the given CPUs that share a physical core (hyper-threads)."""
    cpus = set(cpus)
    return sorted({tuple(sorted((c, s))) for c in cpus for s in thread_siblings(c) if s != c and s in cpus})


def cpu_model():
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return None


def parse_cwsa_log(text):
    """Throughput and outcome details printed by cwsa (None where a mode does not print them).

    best_ever is the lowest cost any walk reached (tabu and PT walks, kept across D-core reseeds);
    callers keep it only for the methods marked best_ever in METHODS. final_best_cost is the best cost among the
    walks at exit and is meaningful for every walk-based mode.
    """
    info = dict(
        moves_per_second=None, moves=None, final_best_cost=None, best_ever=None, completed_by_core=None
    )
    final = re.findall(r"^(?:gpu|cpu): .*?, ([\d.e+]+) moves/s", text, re.M)
    progress = re.findall(r"^\s+t=\d+\s+best cost=-?\d+\s+[\d.]+s\s+([\d.e+]+) moves/s", text, re.M)
    rate = final or progress
    if rate:
        info["moves_per_second"] = float(rate[-1])
    result = re.findall(r"^RESULT (.*)$", text, re.M)
    if result:
        fields = dict(re.findall(r"(\w+)=(-?\d+)", result[-1]))
        info["moves"] = int(fields["moves"]) if "moves" in fields else None
        if "dcore_rounds" in fields:
            info["dcore_rounds"] = int(fields["dcore_rounds"])
        walk_cost = fields.get("walk_cost", fields.get("best") if "moves" in fields else None)
        info["final_best_cost"] = int(walk_cost) if walk_cost is not None else None
        info["best_ever"] = int(fields["bestEver"]) if "bestEver" in fields else None
        info["completed_by_core"] = "completed by difference core" in result[-1]
    repairs = re.findall(r"^lns: (?:\d+-for-\d+ exchange after )?(\d+) iterations\b", text, re.M)
    if repairs:
        info["repairs"] = int(repairs[-1])
    checkpoint = re.search(
        r"^CHECKPOINT work_done=(\d+) search_seconds=([\d.]+) exhausted=([01])$", text, re.M
    )
    if checkpoint:
        work, seconds, exhausted = checkpoint.groups()
        info.update(
            checkpoint_work_done=int(work),
            checkpoint_search_seconds=float(seconds),
            checkpoint_exhausted=exhausted == "1",
        )
    return info


def classify_gpu(samples, expected, pids, own_pids, samplers):
    """Judge GPU sharing from sampler output.

    samples: rows read from the state sampler; expected: rows a healthy sampler would write;
    pids: compute PIDs the process sampler saw; own_pids: the trial's solver PIDs;
    samplers: {name: dict(alive=..., returncode=...)} for the state and process samplers.
    The trial's solver is a single CUDA process, so two or more distinct PIDs always mean sharing.
    Clean needs positive evidence: state samples, and the solver itself seen on the GPU (which
    also shows the process sampler worked). Missing evidence is unknown, however short the trial.
    """
    unknown = [
        f"{name} sampler exited early (returncode {s['returncode']})"
        for name, s in samplers.items()
        if not s["alive"]
    ]
    if samples == 0:
        unknown.append("no GPU state samples")
    elif expected >= 2 and samples < MIN_COVERAGE * expected:
        unknown.append(f"GPU state coverage {samples}/{expected:.0f} samples")
    if pids & own_pids:
        foreign = sorted(pids - own_pids)
    elif len(pids) > 1:
        foreign = sorted(pids)  # cannot tell which is ours, but at most one is
    else:
        foreign = []
        if pids:
            unknown.append(f"compute PID {sorted(pids)} does not match solver PIDs (PID namespace?)")
        else:
            unknown.append("process sampler saw no compute process, not even the solver")
    if foreign:
        return "interference", [f"foreign GPU process(es) {foreign}"], foreign
    return ("unknown" if unknown else "clean"), unknown, foreign


class TrialMonitor:
    """Start before the solvers launch; call stop() after they are reaped, before verification."""

    def __init__(self, directory, cpus, gpu=None, interval=1.0, sampler_cpus=None):
        self.directory, self.cpus, self.gpu = Path(directory), list(cpus), gpu
        # The period nvidia-smi actually uses; coverage is judged against this, not the request.
        self.interval = max(MIN_SAMPLE_INTERVAL, interval) if interval > 0 else 0.0
        self.sampler_cpus = sampler_cpus or self.cpus
        self.sibling_cpus = sorted({s for c in self.cpus for s in thread_siblings(c)} - set(self.cpus))
        self.samplers = {}
        self.load_start = os.getloadavg()
        self.wall_start = time.monotonic()
        if gpu is not None and self.interval > 0:
            ms = str(round(self.interval * 1000))
            self._sampler(
                "gpu_samples",
                ["--query-gpu=" + ",".join(GPU_FIELDS), "--format=csv,noheader,nounits", "-lms", ms],
            )
            self._sampler(
                "gpu_apps",
                ["--query-compute-apps=pid,used_memory", "--format=csv,noheader,nounits", "-lms", ms],
            )
        # Snapshot after the samplers started so their start-up is outside the window.
        self.children_start = children_cpu_seconds()
        self.self_start = self_cpu_seconds()
        self.busy_start = cpu_busy_seconds(self.cpus + self.sibling_cpus)

    def _sampler(self, name, args):
        cpus = self.sampler_cpus
        output = (self.directory / f"{name}.csv").open("w")
        errors = (self.directory / f"{name}.err").open("w")
        try:
            process = subprocess.Popen(
                ["nvidia-smi", "-i", str(self.gpu), *args],
                stdout=output,
                stderr=errors,
                start_new_session=True,
                preexec_fn=lambda: os.sched_setaffinity(0, cpus),
            )
        except OSError as error:
            errors.write(f"could not start nvidia-smi: {error}\n")
            output.close()
            errors.close()
            self.samplers[name] = None
            return
        self.samplers[name] = (process, output, errors)

    def stop(self, own_pids, workers):
        """Summarise the trial; own_pids are every solver process the trial launched."""
        elapsed = time.monotonic() - self.wall_start
        own = children_cpu_seconds() - self.children_start
        busy_end = cpu_busy_seconds(self.cpus + self.sibling_cpus)
        live = [s for s in self.samplers.values() if s]
        sampler_cpu = sum(process_cpu_seconds(p.pid) for p, _, _ in live)
        harness_cpu = self_cpu_seconds() - self.self_start
        status = {}
        for name, sampler in self.samplers.items():
            if sampler is None:
                status[name] = dict(alive=False, returncode=None, reaped=True)
                continue
            process, output, errors = sampler
            alive, returncode = process.poll() is None, process.returncode
            reaped = stop_process(process)
            output.close()
            errors.close()
            status[name] = dict(alive=alive, returncode=returncode, reaped=reaped)
        busy = sum(busy_end.get(c, 0) - self.busy_start.get(c, 0) for c in self.cpus)
        if set(self.sampler_cpus) & set(self.cpus):
            busy -= sampler_cpu
        capacity = max(elapsed * len(self.cpus), 1e-9)
        foreign_fraction = max(0.0, busy - own) / capacity
        # Siblings run no solver thread. The harness and samplers avoid them when spare cores
        # exist; when they fall back onto siblings, their own CPU time is not foreign.
        sibling_busy = sum(busy_end.get(c, 0) - self.busy_start.get(c, 0) for c in self.sibling_cpus)
        harness_on_siblings = bool(set(self.sampler_cpus) & set(self.sibling_cpus))
        if harness_on_siblings:
            sibling_busy -= sampler_cpu + harness_cpu
        sibling_fraction = (
            max(0.0, sibling_busy) / max(elapsed * len(self.sibling_cpus), 1e-9)
            if self.sibling_cpus
            else None
        )
        summary = dict(
            elapsed_seconds=elapsed,
            assigned_cpus=self.cpus,
            own_cpu_seconds=own,
            # Share of the solver's allotted cores it kept busy (per worker for independent workers).
            effective_cpu_utilization=own / max(elapsed * workers, 1e-9),
            assigned_cpu_busy_seconds=busy,
            foreign_cpu_fraction=foreign_fraction,
            sibling_cpus=self.sibling_cpus,
            harness_on_sibling_cpus=harness_on_siblings,
            # Busy share of the siblings' capacity; None when the assigned cores have no free sibling.
            foreign_sibling_cpu_fraction=sibling_fraction,
            loadavg_start=self.load_start,
            loadavg_end=os.getloadavg(),
        )
        if self.gpu is not None:
            summary["gpu"] = (
                self._gpu_summary(set(own_pids), elapsed, status)
                if self.interval > 0
                else dict(status="unknown", reasons=["GPU sampling disabled (--monitor-interval 0)"])
            )
        return summary

    def _gpu_summary(self, own_pids, elapsed, samplers):
        rows = []
        for line in (self.directory / "gpu_samples.csv").read_text(errors="replace").splitlines():
            parts = [x.strip() for x in line.split(",")]
            if len(parts) != len(GPU_FIELDS):
                continue
            try:
                rows.append([float(x) for x in parts[1:]])
            except ValueError:
                continue
        pids = set()
        for line in (self.directory / "gpu_apps.csv").read_text(errors="replace").splitlines():
            head = line.split(",")[0].strip()
            if head.isdigit():
                pids.add(int(head))
        expected = elapsed / self.interval
        state, reasons, foreign = classify_gpu(len(rows), expected, pids, own_pids, samplers)

        def column(i):
            return [r[i] for r in rows]

        errors = {
            name: (self.directory / f"{name}.err").read_text(errors="replace")[-500:]
            for name in samplers
            if (self.directory / f"{name}.err").exists()
        }
        return dict(
            status=state,
            reasons=reasons,
            samples=len(rows),
            expected_samples=expected,
            sample_interval_seconds=self.interval,
            samplers=samplers,
            sampler_stderr={k: v for k, v in errors.items() if v},
            util_mean=statistics.fmean(column(0)) if rows else None,
            memory_used_max_mib=max(column(1)) if rows else None,
            power_mean_w=statistics.fmean(column(2)) if rows else None,
            sm_clock_median_mhz=statistics.median(column(3)) if rows else None,
            sm_clock_min_mhz=min(column(3)) if rows else None,
            temperature_max_c=max(column(4)) if rows else None,
            compute_pids_seen=sorted(pids),
            foreign_pids=foreign,
        )


def assess(monitor, max_foreign_cpu):
    """(status, interference reasons, unknown reasons) for one trial; status is clean,
    interference or unknown. Throughput outliers are judged in the report, separately."""
    interference, unknown = [], []
    if not monitor:
        return "unknown", interference, ["not monitored"]
    if monitor["elapsed_seconds"] < MIN_WINDOW:
        unknown.append(f"CPU window {monitor['elapsed_seconds']:.2f}s < {MIN_WINDOW:g}s")
    else:
        if monitor["foreign_cpu_fraction"] > max_foreign_cpu:
            interference.append(f"foreign CPU load {monitor['foreign_cpu_fraction']:.0%} on assigned cores")
        sibling = monitor.get("foreign_sibling_cpu_fraction")
        if sibling is not None and sibling > max_foreign_cpu:
            interference.append(
                f"foreign CPU load {sibling:.0%} on SMT siblings {monitor['sibling_cpus']} of assigned cores"
            )
    gpu = monitor.get("gpu")
    if gpu is not None:
        (interference if gpu["status"] == "interference" else unknown).extend(gpu["reasons"])
    status = "interference" if interference else "unknown" if unknown else "clean"
    return status, interference, unknown
