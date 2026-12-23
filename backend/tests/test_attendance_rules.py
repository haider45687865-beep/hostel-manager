from datetime import datetime, timezone

import pytest
from fastapi import HTTPException

from app.db.domain_models import AttendancePunctuality, AttendanceStatus
from app.services.attendance import (
    _ensure_marking_allowed,
    _is_quiet_hours,
    _punctuality_for,
    _status_after,
)


def test_attendance_status_alternates_and_starts_with_check_in():
    assert _status_after(None) == AttendanceStatus.CHECK_IN
    assert _status_after(AttendanceStatus.CHECK_IN) == AttendanceStatus.CHECK_OUT
    assert _status_after(AttendanceStatus.CHECK_OUT) == AttendanceStatus.CHECK_IN


@pytest.mark.parametrize(
    ("utc_value", "is_quiet"),
    [
        (datetime(2026, 12, 23, 18, 59, 59, tzinfo=timezone.utc), False),
        (datetime(2026, 12, 23, 19, 0, tzinfo=timezone.utc), True),
        (datetime(2026, 12, 23, 23, 59, 59, tzinfo=timezone.utc), True),
        (datetime(2026, 12, 24, 0, 0, tzinfo=timezone.utc), False),
        (datetime(2026, 12, 23, 17, 0, tzinfo=timezone.utc), False),
    ],
)
def test_quiet_hours_are_checked_in_utc_plus_five(utc_value, is_quiet):
    assert _is_quiet_hours(utc_value) is is_quiet
    if is_quiet:
        with pytest.raises(HTTPException) as error:
            _ensure_marking_allowed(utc_value)
        assert error.value.status_code == 422
    else:
        _ensure_marking_allowed(utc_value)


def test_check_in_is_late_only_after_ten_pm_local_time():
    at_ten_pm = datetime(2026, 12, 23, 17, 0, tzinfo=timezone.utc)
    after_ten_pm = datetime(2026, 12, 23, 17, 0, 1, tzinfo=timezone.utc)

    assert _punctuality_for(AttendanceStatus.CHECK_IN, at_ten_pm) == AttendancePunctuality.ON_TIME
    assert _punctuality_for(AttendanceStatus.CHECK_IN, after_ten_pm) == AttendancePunctuality.LATE
    assert _punctuality_for(AttendanceStatus.CHECK_OUT, after_ten_pm) is None
