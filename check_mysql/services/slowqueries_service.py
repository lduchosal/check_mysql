"""Slow queries service implementation."""

from __future__ import annotations

from check_mysql.core.exceptions import ValidationError
from check_mysql.core.logging_config import get_verbose_logger
from check_mysql.core.models import MySQLClientProtocol, ServiceResult

#: Shortest uptime the hourly rate is averaged over, so that a single slow
#: query right after a restart does not extrapolate to a high rate.
MIN_RATE_UPTIME = 3600


class SlowQueriesService:
    """Service checking the Slow_queries counter, or its average hourly rate."""

    def __init__(
        self,
        client: MySQLClientProtocol,
        verbose_level: int = 0,
        *,
        per_hour: bool = False,
    ) -> None:
        """Initialize with a MySQL client; per_hour probes the rate instead of the counter."""
        self.client = client
        self.per_hour = per_hour
        self.logger = get_verbose_logger(__name__, verbose_level)

    def get_result(self) -> ServiceResult:
        """
        Return the slow queries recorded since server start.

        The probed value is the cumulative counter, or with per_hour the average hourly rate since
        server start (uptime counted as one hour at least).

        Raises:
            ValidationError: If the server does not report a numeric counter, or with per_hour a
                numeric Uptime.
        """
        self.logger.method_entry("get_result")

        status = self.client.get_global_status()
        raw = status.get("Slow_queries")
        if raw is None:
            raise ValidationError("No Slow_queries in SHOW GLOBAL STATUS")
        try:
            slow = int(raw)
        except ValueError as exc:
            raise ValidationError(f"Invalid Slow_queries value: {raw!r}") from exc

        result = (
            self._rate_result(slow, status)
            if self.per_hour
            else self._counter_result(slow, status)
        )

        self.logger.info(f"Slow queries: {slow}")
        self.logger.method_exit("get_result", result)
        return result

    def _counter_result(self, slow: int, status: dict[str, str]) -> ServiceResult:
        """Build the result probing the cumulative counter."""
        uptime = self._read_uptime(status)
        detail = f"{slow} slow queries since server start"
        if uptime > 0:
            rate = slow * 3600.0 / uptime
            detail = f"{detail} ({rate:.2f}/hour over {uptime} seconds)"
        return {"value": slow, "details": [detail], "uom": "c"}

    @staticmethod
    def _rate_result(slow: int, status: dict[str, str]) -> ServiceResult:
        """
        Build the result probing the average hourly rate since server start.

        Raises:
            ValidationError: If Uptime is missing or invalid, the rate being then incomputable.
        """
        raw = status.get("Uptime")
        if raw is None:
            raise ValidationError(
                "No Uptime in SHOW GLOBAL STATUS, hourly rate not computable"
            )
        try:
            uptime = int(raw)
        except ValueError as exc:
            raise ValidationError(f"Invalid Uptime value: {raw!r}") from exc
        if uptime < 0:
            raise ValidationError(f"Invalid Uptime value: {raw!r}")

        rate = round(slow * 3600.0 / max(uptime, MIN_RATE_UPTIME), 2)
        detail = (
            f"{rate:.2f} slow queries/hour ({slow} slow queries over {uptime} seconds)"
        )
        return {"value": rate, "details": [detail]}

    @staticmethod
    def _read_uptime(status: dict[str, str]) -> int:
        """Read the Uptime counter, tolerating a missing or invalid value."""
        try:
            return int(status.get("Uptime", "0"))
        except ValueError:
            return 0
