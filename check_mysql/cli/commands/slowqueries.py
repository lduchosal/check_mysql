"""Slow queries command for CLI."""

# pyright: reportUnusedFunction=false

from functools import partial
from typing import Any

import click

from check_mysql.cli.decorators import common_options
from check_mysql.cli.handlers import run_check
from check_mysql.services.slowqueries_service import SlowQueriesService


def register_slowqueries_commands(main_group: Any) -> None:
    """Register the slowqueries command with the main CLI group."""

    @main_group.command("slowqueries")
    @common_options
    @click.option(
        "--per-hour",
        is_flag=True,
        help="Compare the average hourly rate since server start instead of the counter",
    )
    def slowqueries_cmd(
        config: str,
        verbose: int,
        hostname: str | None,
        port: int | None,
        warning: str | None,
        critical: str | None,
        per_hour: bool,
    ) -> None:
        """
        Check the Slow_queries counter since server start.

        With --per-hour the thresholds apply to the average hourly rate since server start
        (defaults W 10, C 60) instead of the cumulative counter (defaults W 100, C 1000).
        """
        default_warning, default_critical = (
            ("10", "60") if per_hour else ("100", "1000")
        )
        warning = warning if warning is not None else default_warning
        critical = critical if critical is not None else default_critical

        run_check(
            partial(SlowQueriesService, per_hour=per_hour),
            "slowqueries",
            config=config,
            verbose=verbose,
            hostname=hostname,
            port=port,
            warning=warning,
            critical=critical,
        )
