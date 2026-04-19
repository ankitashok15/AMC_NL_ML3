"""Routing and scheme hints."""

from __future__ import annotations

from amc_nl_runtime.models import RouteKind
from amc_nl_runtime.routing import classify_route, resolve_scheme_hint


def test_advisory_route():
    assert classify_route("Which fund should I buy for retirement?") == RouteKind.ADVISORY


def test_performance_route():
    assert classify_route("What was the 5 year CAGR of HDFC Mid-Cap?") == RouteKind.PERFORMANCE_QUERY


def test_factual_route():
    assert classify_route("What is the expense ratio for HDFC Mid-Cap Direct Growth?") == RouteKind.FACTUAL


def test_resolve_scheme_mid_cap():
    sid = resolve_scheme_hint("HDFC Mid-Cap expense ratio")
    assert sid == "hdfc-mid-cap-direct-growth"
