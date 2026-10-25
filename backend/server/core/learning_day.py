from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo


LEARNING_TIMEZONE = ZoneInfo("Asia/Seoul")
LEARN_AHEAD_LIMIT = timedelta(minutes=20)
MAX_DAILY_EXPOSURES = 5
STAGE2_UNLOCK_COUNT = 100


def learning_day_bounds(now: datetime | None = None) -> tuple[datetime, datetime]:
    current = now or datetime.now(timezone.utc)
    local = current.astimezone(LEARNING_TIMEZONE)
    start_local = local.replace(hour=0, minute=0, second=0, microsecond=0)
    end_local = start_local + timedelta(days=1)
    return start_local.astimezone(timezone.utc), end_local.astimezone(timezone.utc)
