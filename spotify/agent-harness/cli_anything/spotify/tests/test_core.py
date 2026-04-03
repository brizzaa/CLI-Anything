"""
test_core.py — Unit tests per cli-anything-spotify (senza dipendenze esterne).
"""

import datetime
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

from cli_anything.spotify.core.day_playlist import (
    build_day_profile, _get_time_period, _get_season, _clamp, DAY_PROFILES, TIME_MODIFIERS,
)
from cli_anything.spotify.core.session import (
    get_session, set_logged_in, clear_session,
)


# ── Session tests ──────────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def clean_session(tmp_path, monkeypatch):
    import cli_anything.spotify.core.session as sess_mod
    tmp_file = tmp_path / "test_session.json"
    monkeypatch.setattr(sess_mod, "SESSION_FILE", tmp_file)
    yield
    if tmp_file.exists():
        tmp_file.unlink()


class TestSession:
    def test_session_initially_empty(self):
        assert get_session() == {}

    def test_set_logged_in(self):
        data = set_logged_in("user123", "Luca")
        assert data["user_id"] == "user123"
        assert data["display_name"] == "Luca"

    def test_clear_session(self):
        set_logged_in("user123", "Luca")
        clear_session()
        assert get_session() == {}

    def test_session_persists(self):
        set_logged_in("myid", "MyName")
        assert get_session()["user_id"] == "myid"
        assert get_session()["display_name"] == "MyName"


# ── Day profile helpers ────────────────────────────────────────────────────────

class TestTimePeriod:
    def test_morning(self):
        assert _get_time_period(7) == "morning"
        assert _get_time_period(6) == "morning"
        assert _get_time_period(11) == "morning"

    def test_afternoon(self):
        assert _get_time_period(12) == "afternoon"
        assert _get_time_period(16) == "afternoon"

    def test_evening(self):
        assert _get_time_period(17) == "evening"
        assert _get_time_period(21) == "evening"

    def test_night(self):
        assert _get_time_period(22) == "night"
        assert _get_time_period(0) == "night"
        assert _get_time_period(5) == "night"


class TestSeason:
    def test_spring(self):
        assert _get_season(3) == "spring"
        assert _get_season(5) == "spring"

    def test_summer(self):
        assert _get_season(6) == "summer"
        assert _get_season(8) == "summer"

    def test_autumn(self):
        assert _get_season(9) == "autumn"
        assert _get_season(11) == "autumn"

    def test_winter(self):
        assert _get_season(12) == "winter"
        assert _get_season(1) == "winter"
        assert _get_season(2) == "winter"


class TestClamp:
    def test_within_range(self):
        assert _clamp(0.5) == 0.5

    def test_below_min(self):
        assert _clamp(-0.1) == 0.0

    def test_above_max(self):
        assert _clamp(1.5) == 1.0

    def test_custom_range(self):
        assert _clamp(50, 0, 100) == 50
        assert _clamp(-5, 0, 100) == 0
        assert _clamp(200, 0, 100) == 100


# ── Day profile builder ────────────────────────────────────────────────────────

class TestBuildDayProfile:
    def _dt(self, weekday, hour, month):
        """Create a datetime with specific weekday, hour, month."""
        # Find a date with the given weekday
        base = datetime.datetime(2026, month, 1, hour, 0)
        days_ahead = (weekday - base.weekday()) % 7
        return base.replace(day=1 + days_ahead)

    def test_profile_has_required_fields(self):
        dt = datetime.datetime(2026, 3, 16, 9, 0)  # Monday morning, spring
        profile = build_day_profile(dt)
        required = ["weekday", "weekday_name", "time_period", "season",
                    "profile_name", "genres", "energy", "valence",
                    "danceability", "acousticness", "min_popularity"]
        for field in required:
            assert field in profile, f"Missing field: {field}"

    def test_monday_morning_energy_high(self):
        dt = datetime.datetime(2026, 3, 16, 8, 0)  # Monday 8am
        profile = build_day_profile(dt)
        assert profile["weekday"] == 0
        assert profile["time_period"] == "morning"
        assert profile["energy"] >= 0.80  # Monday Grind + morning boost

    def test_sunday_low_energy(self):
        dt = datetime.datetime(2026, 3, 22, 14, 0)  # Sunday afternoon
        profile = build_day_profile(dt)
        assert profile["weekday"] == 6
        assert profile["energy"] < 0.55  # Sunday Soul is low energy

    def test_friday_high_energy(self):
        dt = datetime.datetime(2026, 3, 20, 20, 0)  # Friday evening
        profile = build_day_profile(dt)
        assert profile["weekday"] == 4
        assert profile["energy"] >= 0.75

    def test_audio_features_in_range(self):
        for weekday in range(7):
            for hour in [8, 14, 19, 23]:
                dt = datetime.datetime(2026, 6, 1 + weekday, hour, 0)
                p = build_day_profile(dt)
                assert 0.0 <= p["energy"] <= 1.0
                assert 0.0 <= p["valence"] <= 1.0
                assert 0.0 <= p["danceability"] <= 1.0
                assert 0.0 <= p["acousticness"] <= 1.0

    def test_genres_max_five(self):
        for month in [1, 4, 7, 10]:
            for weekday in range(7):
                dt = datetime.datetime(2026, month, 1 + weekday, 10, 0)
                p = build_day_profile(dt)
                assert len(p["genres"]) <= 5

    def test_uses_current_time_by_default(self):
        profile = build_day_profile()  # No dt = now
        now = datetime.datetime.now()
        assert profile["weekday"] == now.weekday()

    def test_winter_increases_acousticness(self):
        dt_winter = datetime.datetime(2026, 1, 5, 10, 0)  # Winter Monday
        dt_summer = datetime.datetime(2026, 7, 6, 10, 0)  # Summer Monday
        p_winter = build_day_profile(dt_winter)
        p_summer = build_day_profile(dt_summer)
        assert p_winter["acousticness"] > p_summer["acousticness"]

    def test_night_lower_energy_than_morning(self):
        dt_morning = datetime.datetime(2026, 3, 16, 8, 0)
        dt_night = datetime.datetime(2026, 3, 16, 23, 0)
        p_morning = build_day_profile(dt_morning)
        p_night = build_day_profile(dt_night)
        assert p_morning["energy"] > p_night["energy"]

    def test_all_seven_days_have_profiles(self):
        for weekday in range(7):
            dt = datetime.datetime(2026, 3, 16 + weekday, 10, 0)
            profile = build_day_profile(dt)
            assert profile["profile_name"]
            assert profile["weekday"] == weekday

    def test_weekday_name_italian(self):
        days = ["Lunedì", "Martedì", "Mercoledì", "Giovedì", "Venerdì", "Sabato", "Domenica"]
        for i, name in enumerate(days):
            dt = datetime.datetime(2026, 3, 16 + i, 10, 0)
            assert build_day_profile(dt)["weekday_name"] == name
