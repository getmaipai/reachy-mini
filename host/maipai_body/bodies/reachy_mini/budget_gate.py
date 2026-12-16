"""Slice 7 budget gate: pure comparison of stock and proposed profiles.

The gate takes measurement samples recorded on the robot (idle and peak RSS and
PSS, CPU per core, frame misses, duck and stop latency, temperature and the
throttling flag) and reports whether the proposed profile fits the budget next
to the stock one. No I/O, no threads, no clocks: callers supply everything.
"""

from __future__ import annotations

from dataclasses import dataclass, field

# Untuned guesses from the attention design. Every number below is a proposal
# that still needs robot measurements before it counts as a limit.
DEFAULT_IDLE_RSS_MB = 96.0
DEFAULT_PEAK_RSS_MB = 128.0
DEFAULT_PEAK_PSS_MB = 128.0
DEFAULT_CPU_FRACTION_MAX = 0.85
DEFAULT_FRAME_MISSES_MAX = 12
DEFAULT_DUCK_LATENCY_P95_MS = 250.0
DEFAULT_STOP_LATENCY_P95_MS = 400.0
DEFAULT_TEMPERATURE_C = 80.0
DEFAULT_MEMORY_GROWTH_MB = 32.0


@dataclass(frozen=True)
class BudgetSample:
    """One recorded run of either profile."""

    label: str
    idle_rss_mb: float | None = None
    peak_rss_mb: float | None = None
    idle_pss_mb: float | None = None
    peak_pss_mb: float | None = None
    cpu_per_core: tuple[float, ...] | None = None
    frame_misses: int | None = None
    duck_latency_ms: tuple[float, ...] | None = None
    stop_latency_ms: tuple[float, ...] | None = None
    temperature_c: float | None = None
    throttled: bool | None = None


@dataclass(frozen=True)
class BudgetLimits:
    """Budget thresholds. Defaults are untuned guesses pending measurements."""

    peak_rss_mb: float = DEFAULT_PEAK_RSS_MB
    peak_pss_mb: float = DEFAULT_PEAK_PSS_MB
    cpu_fraction_max: float = DEFAULT_CPU_FRACTION_MAX
    frame_misses_max: int = DEFAULT_FRAME_MISSES_MAX
    duck_latency_p95_ms: float = DEFAULT_DUCK_LATENCY_P95_MS
    stop_latency_p95_ms: float = DEFAULT_STOP_LATENCY_P95_MS
    temperature_c: float = DEFAULT_TEMPERATURE_C
    memory_growth_mb: float = DEFAULT_MEMORY_GROWTH_MB


@dataclass(frozen=True)
class ProfileSummary:
    """Pooled numbers for every sample recorded under one profile label."""

    profile: str
    samples: int
    idle_rss_mb: float
    peak_rss_mb: float
    idle_pss_mb: float
    peak_pss_mb: float
    cpu_fraction_max: float
    frame_misses: int
    duck_latency_p50_ms: float
    duck_latency_p95_ms: float
    stop_latency_p50_ms: float
    stop_latency_p95_ms: float
    temperature_max_c: float
    throttled: bool


@dataclass(frozen=True)
class BudgetReport:
    """Gate verdict plus the pooled summaries and stock to proposed deltas."""

    passed: bool
    failures: tuple[str, ...]
    profiles: dict[str, ProfileSummary] = field(default_factory=dict)
    deltas: dict[str, float] = field(default_factory=dict)

    def text(self) -> str:
        lines = [f"budget gate: {'pass' if self.passed else 'fail'}"]
        for name in sorted(self.profiles):
            summary = self.profiles[name]
            lines.append(
                f"{name}: {summary.samples} samples, peak RSS {summary.peak_rss_mb:.1f} MB, "
                f"peak PSS {summary.peak_pss_mb:.1f} MB, CPU max {summary.cpu_fraction_max:.2f}, "
                f"{summary.frame_misses} frame misses, "
                f"duck p95 {summary.duck_latency_p95_ms:.1f} ms, "
                f"stop p95 {summary.stop_latency_p95_ms:.1f} ms, "
                f"temperature {summary.temperature_max_c:.1f} C"
            )
        for key in sorted(self.deltas):
            lines.append(f"delta {key}: {self.deltas[key]:+.1f}")
        for failure in self.failures:
            lines.append(failure)
        return "\n".join(lines)


def percentile(values: tuple[float, ...], q: float) -> float:
    """Linear-interpolated percentile over an already collected value tuple."""
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    position = (len(ordered) - 1) * (q / 100.0)
    low = int(position)
    high = min(low + 1, len(ordered) - 1)
    weight = position - low
    return ordered[low] * (1.0 - weight) + ordered[high] * weight


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


_MISSING_HINTS: tuple[tuple[str, str], ...] = (
    ("idle_rss_mb", "record idle RSS from smaps_rollup while the profile sits still"),
    ("peak_rss_mb", "record peak RSS from smaps_rollup during sustained audio and motion"),
    ("idle_pss_mb", "record idle PSS from smaps_rollup while the profile sits still"),
    ("peak_pss_mb", "record peak PSS from smaps_rollup during sustained audio and motion"),
    ("cpu_per_core", "record CPU per core as a fraction from /proc/stat during the same run"),
    ("frame_misses", "count frame misses from the vision loop counters during the run"),
    ("duck_latency_ms", "record duck latency samples from speech onset to reduced gain"),
    ("stop_latency_ms", "record stop latency samples from command to halted motion"),
    ("temperature_c", "record CPU temperature from the thermal zone during the run"),
    ("throttled", "record the throttled flag from the firmware status during the run"),
)


def _missing_fields(sample: BudgetSample) -> list[str]:
    missing: list[str] = []
    for name, hint in _MISSING_HINTS:
        value = getattr(sample, name)
        if value is None or (isinstance(value, (tuple, list)) and not value):
            missing.append(hint)
    return missing


def summarize_profile(profile: str, samples: list[BudgetSample]) -> ProfileSummary:
    """Pool the samples recorded under one profile label into a single summary."""
    duck = [value for sample in samples for value in (sample.duck_latency_ms or ())]
    stop = [value for sample in samples for value in (sample.stop_latency_ms or ())]
    cpu = [value for sample in samples for value in (sample.cpu_per_core or ())]
    return ProfileSummary(
        profile=profile,
        samples=len(samples),
        idle_rss_mb=_mean([s.idle_rss_mb for s in samples if s.idle_rss_mb is not None]),
        peak_rss_mb=max((s.peak_rss_mb for s in samples if s.peak_rss_mb is not None), default=0.0),
        idle_pss_mb=_mean([s.idle_pss_mb for s in samples if s.idle_pss_mb is not None]),
        peak_pss_mb=max((s.peak_pss_mb for s in samples if s.peak_pss_mb is not None), default=0.0),
        cpu_fraction_max=max(cpu, default=0.0),
        frame_misses=sum(s.frame_misses for s in samples if s.frame_misses is not None),
        duck_latency_p50_ms=percentile(tuple(duck), 50.0),
        duck_latency_p95_ms=percentile(tuple(duck), 95.0),
        stop_latency_p50_ms=percentile(tuple(stop), 50.0),
        stop_latency_p95_ms=percentile(tuple(stop), 95.0),
        temperature_max_c=max(
            (s.temperature_c for s in samples if s.temperature_c is not None), default=0.0
        ),
        throttled=any(bool(s.throttled) for s in samples),
    )


def evaluate(
    samples: list[BudgetSample], limits: BudgetLimits = BudgetLimits()
) -> BudgetReport:
    """Run the budget gate over recorded samples and compare both profiles."""
    failures: list[str] = []
    grouped: dict[str, list[BudgetSample]] = {}
    for sample in samples:
        grouped.setdefault(sample.label, []).append(sample)
        for hint in _missing_fields(sample):
            failures.append(f"{sample.label}: {hint}")
        for name in (
            "idle_rss_mb",
            "peak_rss_mb",
            "idle_pss_mb",
            "peak_pss_mb",
            "temperature_c",
        ):
            value = getattr(sample, name)
            if isinstance(value, float) and value < 0.0:
                failures.append(f"{sample.label}: {name} is negative; re-record the run")

    if not samples:
        failures.append("no samples recorded; run both profiles and record their measurements")
    if "stock" not in grouped:
        failures.append("stock profile missing; record a stock run for comparison")
    if "proposed" not in grouped:
        failures.append("proposed profile missing; record a proposed run for comparison")

    profiles = {label: summarize_profile(label, group) for label, group in grouped.items()}

    for label in sorted(profiles):
        summary = profiles[label]
        if summary.peak_rss_mb > limits.peak_rss_mb:
            failures.append(
                f"{label}: peak RSS {summary.peak_rss_mb:.1f} MB exceeds the "
                f"{limits.peak_rss_mb:.1f} MB limit"
            )
        if summary.peak_pss_mb > limits.peak_pss_mb:
            failures.append(
                f"{label}: peak PSS {summary.peak_pss_mb:.1f} MB exceeds the "
                f"{limits.peak_pss_mb:.1f} MB limit"
            )
        if summary.cpu_fraction_max > limits.cpu_fraction_max:
            failures.append(
                f"{label}: CPU fraction {summary.cpu_fraction_max:.2f} on one core exceeds the "
                f"{limits.cpu_fraction_max:.2f} limit"
            )
        if summary.frame_misses > limits.frame_misses_max:
            failures.append(
                f"{label}: {summary.frame_misses} frame misses exceed the "
                f"{limits.frame_misses_max} limit"
            )
        if summary.duck_latency_p95_ms > limits.duck_latency_p95_ms:
            failures.append(
                f"{label}: duck latency p95 {summary.duck_latency_p95_ms:.1f} ms exceeds the "
                f"{limits.duck_latency_p95_ms:.1f} ms limit"
            )
        if summary.stop_latency_p95_ms > limits.stop_latency_p95_ms:
            failures.append(
                f"{label}: stop latency p95 {summary.stop_latency_p95_ms:.1f} ms exceeds the "
                f"{limits.stop_latency_p95_ms:.1f} ms limit"
            )
        if summary.temperature_max_c > limits.temperature_c:
            failures.append(
                f"{label}: temperature {summary.temperature_max_c:.1f} C exceeds the "
                f"{limits.temperature_c:.1f} C limit"
            )
        if summary.throttled:
            failures.append(f"{label}: throttled flag set during the run; lower the load")

    deltas: dict[str, float] = {}
    if "stock" in profiles and "proposed" in profiles:
        stock = profiles["stock"]
        proposed = profiles["proposed"]
        deltas = {
            "idle_rss_mb": proposed.idle_rss_mb - stock.idle_rss_mb,
            "peak_rss_mb": proposed.peak_rss_mb - stock.peak_rss_mb,
            "idle_pss_mb": proposed.idle_pss_mb - stock.idle_pss_mb,
            "peak_pss_mb": proposed.peak_pss_mb - stock.peak_pss_mb,
            "cpu_fraction_max": proposed.cpu_fraction_max - stock.cpu_fraction_max,
            "frame_misses": float(proposed.frame_misses - stock.frame_misses),
            "duck_latency_p95_ms": proposed.duck_latency_p95_ms - stock.duck_latency_p95_ms,
            "stop_latency_p95_ms": proposed.stop_latency_p95_ms - stock.stop_latency_p95_ms,
            "temperature_max_c": proposed.temperature_max_c - stock.temperature_max_c,
        }
        growth = proposed.peak_rss_mb - stock.peak_rss_mb
        if growth > limits.memory_growth_mb:
            failures.append(
                f"proposed peak RSS grew {growth:.1f} MB over stock, more than the "
                f"{limits.memory_growth_mb:.1f} MB growth allowance"
            )

    return BudgetReport(
        passed=not failures,
        failures=tuple(failures),
        profiles=profiles,
        deltas=deltas,
    )