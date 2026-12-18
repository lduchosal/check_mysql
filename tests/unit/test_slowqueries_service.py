"""Unit tests for the slow queries service."""

import pytest

from check_mysql.core.exceptions import ValidationError
from check_mysql.services.slowqueries_service import SlowQueriesService
from tests.fixtures.mock_mysql_client import MockMySQLClient


class TestSlowQueriesService:
    """Tests for SlowQueriesService.get_result."""

    def test_returns_the_counter(self):
        """The fixture counter is returned with an hourly rate detail."""
        result = SlowQueriesService(MockMySQLClient()).get_result()
        assert result["value"] == 12
        assert result["uom"] == "c"
        assert "12 slow queries" in result["details"][0]
        assert "/hour" in result["details"][0]

    def test_no_rate_without_uptime(self):
        """Without an Uptime counter the detail skips the rate."""
        client = MockMySQLClient(status={"Slow_queries": "5"})
        result = SlowQueriesService(client).get_result()
        assert result["value"] == 5
        assert "/hour" not in result["details"][0]

    def test_invalid_uptime_is_tolerated(self):
        """A non-numeric Uptime only drops the rate detail."""
        client = MockMySQLClient(status={"Slow_queries": "5", "Uptime": "soon"})
        assert SlowQueriesService(client).get_result()["value"] == 5

    def test_missing_counter_raises(self):
        """A server not reporting Slow_queries raises ValidationError."""
        service = SlowQueriesService(MockMySQLClient(status={}))
        with pytest.raises(ValidationError, match="No Slow_queries"):
            service.get_result()

    def test_invalid_counter_raises(self):
        """A non-numeric Slow_queries raises ValidationError."""
        client = MockMySQLClient(status={"Slow_queries": "lots"})
        with pytest.raises(ValidationError, match="Invalid Slow_queries"):
            SlowQueriesService(client).get_result()


class TestSlowQueriesServicePerHour:
    """Tests for SlowQueriesService.get_result in per-hour mode."""

    def test_returns_the_hourly_rate(self):
        """The rate is counter x 3600 / uptime, without the counter unit."""
        client = MockMySQLClient(status={"Slow_queries": "120", "Uptime": "7200"})
        result = SlowQueriesService(client, per_hour=True).get_result()
        assert result["value"] == 60.0
        assert "uom" not in result
        detail = result["details"][0]
        assert detail.startswith("60.00 slow queries/hour")
        assert "120 slow queries over 7200 seconds" in detail

    def test_uptime_under_one_hour_counts_as_one_hour(self):
        """A single slow query 5 minutes after start is 1/hour, not 12/hour."""
        client = MockMySQLClient(status={"Slow_queries": "1", "Uptime": "300"})
        result = SlowQueriesService(client, per_hour=True).get_result()
        assert result["value"] == 1.0
        assert "over 300 seconds" in result["details"][0]

    def test_zero_uptime_counts_as_one_hour(self):
        """A just-started server does not divide by zero."""
        client = MockMySQLClient(status={"Slow_queries": "3", "Uptime": "0"})
        assert SlowQueriesService(client, per_hour=True).get_result()["value"] == 3.0

    def test_missing_uptime_raises(self):
        """Without Uptime the rate is not computable."""
        client = MockMySQLClient(status={"Slow_queries": "5"})
        with pytest.raises(ValidationError, match="No Uptime"):
            SlowQueriesService(client, per_hour=True).get_result()

    @pytest.mark.parametrize("uptime", ["soon", "-5"])
    def test_invalid_uptime_raises(self, uptime):
        """A non-numeric or negative Uptime is rejected."""
        client = MockMySQLClient(status={"Slow_queries": "5", "Uptime": uptime})
        with pytest.raises(ValidationError, match="Invalid Uptime"):
            SlowQueriesService(client, per_hour=True).get_result()
