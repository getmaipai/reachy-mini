"""Slice 7 budget gate: stock versus proposed profile qualification."""

from __future__ import annotations

import math

from maipai_body.bodies.reachy_mini.budget_gate import (
    BudgetLimits,
    BudgetSample,
    evaluate,
    percentile,
    summarize_profile,
)


def _sample(label: str, **overrides) -> BudgetSample:
    base = dict(
        label=label,
        idle_rss_mb=96.0,
        peak_rss_mb=120.0,
        idle_pss_mb=90.0,
        peak_pss_mb=116.0,
        cpu_per_core=(0.35, 0.4, 0.3, 0.45),
        frame_misses=2,
        duck_latency_ms=(80.0, 90.0, 100.0, 110.0),
        stop_latency_ms=(150.0, 160.0, 170.0, 180.0),
        temperature_c=61.0,
        throttled=False,
    )
    base.update(overrides)
    return BudgetSample(**base)


def _pair(**overrides) -> list[BudgetSample]:
    stock_overrides = {k: v for k, v in overrides.items() if k.startswith("stock_")}
    proposed_overrides = {k: v for k, v in overrides.items() if k.startswith("proposed_")}
    stock_kwargs = {k[6:]: v for k, v in stock_overrides.items()}
    proposed_kwargs = {k[9:]: v for k, v in proposed_overrides.items()}
    return [_sample("stock", **stock_kwargs), _sample("proposed", **proposed_kwargs)]


def test_fully_measured_pair_passes():
    report = evaluate(_pair())
    assert report.passed is True
    assert report.failures == ()
    assert set(report.profiles) == {"stock", "proposed"}


def test_missing_peak_rss_names_the_measurement():
    report = evaluate([_sample("stock"), _sample("proposed", peak_rss_mb=None)])
    assert report.passed is False
    assert any("peak RSS" in failure for failure in report.failures)
    assert any("smaps_rollup" in failure for failure in report.failures)


def test_missing_cpu_per_core_fails():
    report = evaluate([_sample("stock"), _sample("proposed", cpu_per_core=None)])
    assert report.passed is False
    assert any("CPU per core" in failure for failure in report.failures)


def test_empty_sample_list_fails():
    report = evaluate([])
    assert report.passed is False
    assert any("record" in failure.lower() for failure in report.failures)


def test_only_stock_samples_fails():
    report = evaluate([_sample("stock")])
    assert report.passed is False
    assert any("proposed" in failure for failure in report.failures)


def test_peak_rss_over_limit_fails():
    report = evaluate(_pair(proposed_peak_rss_mb=200.0))
    assert report.passed is False
    assert any("peak RSS" in failure and "limit" in failure for failure in report.failures)


def test_temperature_over_limit_fails():
    report = evaluate(_pair(proposed_temperature_c=88.0))
    assert report.passed is False
    assert any("temperature" in failure for failure in report.failures)


def test_throttled_flag_fails():
    report = evaluate(_pair(proposed_throttled=True))
    assert report.passed is False
    assert any("throttl" in failure for failure in report.failures)


def test_duck_latency_p95_over_limit_fails():
    report = evaluate(_pair(proposed_duck_latency_ms=(80.0, 90.0, 100.0, 400.0)))
    assert report.passed is False
    assert any("duck" in failure for failure in report.failures)


def test_stop_latency_over_limit_fails():
    report = evaluate(_pair(proposed_stop_latency_ms=(150.0, 160.0, 170.0, 900.0)))
    assert report.passed is False
    assert any("stop" in failure for failure in report.failures)


def test_frame_misses_over_limit_fails():
    report = evaluate(_pair(proposed_frame_misses=40))
    assert report.passed is False
    assert any("frame miss" in failure for failure in report.failures)


def test_memory_growth_against_stock_fails():
    report = evaluate(_pair(stock_peak_rss_mb=100.0, proposed_peak_rss_mb=160.0))
    assert report.passed is False
    assert any("growth" in failure for failure in report.failures)
    assert report.deltas["peak_rss_mb"] == 60.0


def test_custom_limits_are_honored():
    limits = BudgetLimits(peak_rss_mb=250.0, temperature_c=95.0, memory_growth_mb=100.0)
    report = evaluate(_pair(proposed_peak_rss_mb=200.0, proposed_temperature_c=88.0), limits)
    assert report.passed is True


def test_percentile_is_nearest_rank_over_observed_values():
    assert percentile((10.0, 20.0, 30.0, 40.0), 50) == 20.0
    assert percentile((10.0, 20.0, 30.0, 40.0), 0) == 10.0
    assert percentile((10.0,), 95) == 10.0
    assert percentile((10.0, 20.0), 95) == 20.0


def test_plan_td5_p95_is_an_observed_value():
    # Four duck runs: a linear-interpolated p95 would land on 385.0 ms,
    # a value nobody ever measured. The gate must report an observed one.
    samples = [
        _sample(
            "stock",
            duck_latency_ms=(100.0, 120.0, 140.0, 400.0),
            stop_latency_ms=(150.0, 160.0, 170.0, 180.0),
        ),
        _sample("proposed", duck_latency_ms=(90.0, 110.0, 130.0, 380.0)),
    ]
    summary = summarize_profile("stock", [samples[0]])
    assert summary.duck_latency_p95_ms == 400.0
    assert summary.duck_latency_p50_ms == 120.0
    assert summary.stop_latency_p95_ms == 180.0

    report = evaluate(samples)
    assert report.profiles["proposed"].duck_latency_p95_ms == 380.0
    assert report.deltas["duck_latency_p95_ms"] == -20.0
    assert all(math.isclose(value, round(value)) for value in (400.0, 380.0))


def test_summarize_pools_multiple_samples():
    summary = summarize_profile(
        "proposed",
        [
            _sample("proposed", peak_rss_mb=120.0, frame_misses=2, temperature_c=61.0),
            _sample("proposed", peak_rss_mb=140.0, frame_misses=3, temperature_c=70.0),
        ],
    )
    assert summary.samples == 2
    assert summary.peak_rss_mb == 140.0
    assert summary.frame_misses == 5
    assert summary.temperature_max_c == 70.0
    assert summary.cpu_fraction_max == 0.45


def test_negative_measurement_fails():
    report = evaluate([_sample("stock"), _sample("proposed", idle_rss_mb=-4.0)])
    assert report.passed is False
    assert any("negative" in failure for failure in report.failures)


def test_report_lists_both_profiles_and_deltas():
    report = evaluate(_pair(stock_idle_rss_mb=90.0, proposed_idle_rss_mb=100.0))
    assert report.profiles["stock"].idle_rss_mb == 90.0
    assert report.profiles["proposed"].idle_rss_mb == 100.0
    assert report.deltas["idle_rss_mb"] == 10.0
    assert "stock" in report.text()
    assert "proposed" in report.text()