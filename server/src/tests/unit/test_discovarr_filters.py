"""Unit tests for the three new feature gates added to Discovarr:

- app.original_language_filter
- app.new_release_window_days
- app.auto_add_to_radarr

These tests exercise the small helper methods directly against a mocked
Discovarr instance, so they do not touch any live Radarr / Sonarr / TMDB.
"""

from datetime import datetime, timedelta
from unittest.mock import MagicMock

import pytest

from discovarr import Discovarr
from services.response import APIResponse

from tests.unit.base.base_discovarr_tests import mocked_discovarr_instance  # noqa: F401


# ----------------------- original_language_filter ---------------------------

def test_language_filter_keeps_matching_candidate(mocked_discovarr_instance: Discovarr):
    dv = mocked_discovarr_instance
    dv.original_language_filter = "en"
    # An English-language movie
    tmdb_detail = {"original_language": "en"}
    assert dv._should_drop_for_language(tmdb_detail, "Some English Movie") is False


def test_language_filter_drops_non_matching_candidate(mocked_discovarr_instance: Discovarr):
    dv = mocked_discovarr_instance
    dv.original_language_filter = "en"
    # A Korean co-production returned by TMDB with original_language='ko'
    tmdb_detail = {"original_language": "ko"}
    assert dv._should_drop_for_language(tmdb_detail, "Oldboy") is True


def test_language_filter_case_insensitive(mocked_discovarr_instance: Discovarr):
    dv = mocked_discovarr_instance
    dv.original_language_filter = "EN"
    tmdb_detail = {"original_language": "en"}
    assert dv._should_drop_for_language(tmdb_detail, "Some Movie") is False


def test_language_filter_disabled_when_empty(mocked_discovarr_instance: Discovarr):
    dv = mocked_discovarr_instance
    dv.original_language_filter = ""
    tmdb_detail = {"original_language": "fr"}
    assert dv._should_drop_for_language(tmdb_detail, "Amelie") is False


def test_language_filter_none_setting(mocked_discovarr_instance: Discovarr):
    dv = mocked_discovarr_instance
    dv.original_language_filter = None
    tmdb_detail = {"original_language": "fr"}
    assert dv._should_drop_for_language(tmdb_detail, "Amelie") is False


def test_language_filter_missing_tmdb_keeps_candidate(mocked_discovarr_instance: Discovarr):
    dv = mocked_discovarr_instance
    dv.original_language_filter = "en"
    # Missing TMDB metadata should not be a reason to drop (conservative)
    assert dv._should_drop_for_language(None, "Unknown") is False
    assert dv._should_drop_for_language({}, "Unknown") is False


# ----------------------- new_release_window_days ----------------------------

def test_release_window_keeps_recent_movie(mocked_discovarr_instance: Discovarr):
    dv = mocked_discovarr_instance
    dv.new_release_window_days = 400
    recent = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")
    assert dv._should_drop_for_release_window(recent, "Recent Movie") is False


def test_release_window_drops_old_movie(mocked_discovarr_instance: Discovarr):
    dv = mocked_discovarr_instance
    dv.new_release_window_days = 400
    # A 1994 film is older than 400 days ago
    assert dv._should_drop_for_release_window("1994-09-23", "The Shawshank Redemption") is True


def test_release_window_disabled_when_zero(mocked_discovarr_instance: Discovarr):
    dv = mocked_discovarr_instance
    dv.new_release_window_days = 0
    assert dv._should_drop_for_release_window("1960-09-08", "Psycho") is False


def test_release_window_disabled_when_none(mocked_discovarr_instance: Discovarr):
    dv = mocked_discovarr_instance
    dv.new_release_window_days = None
    assert dv._should_drop_for_release_window("1960-09-08", "Psycho") is False


def test_release_window_keeps_when_date_missing(mocked_discovarr_instance: Discovarr):
    dv = mocked_discovarr_instance
    dv.new_release_window_days = 400
    assert dv._should_drop_for_release_window(None, "No date") is False
    assert dv._should_drop_for_release_window("", "No date") is False


def test_release_window_keeps_when_date_unparseable(mocked_discovarr_instance: Discovarr):
    dv = mocked_discovarr_instance
    dv.new_release_window_days = 400
    # Malformed dates should not cause drops
    assert dv._should_drop_for_release_window("not-a-date", "Weird") is False


def test_release_window_accepts_full_datetime_string(mocked_discovarr_instance: Discovarr):
    dv = mocked_discovarr_instance
    dv.new_release_window_days = 400
    # TMDB occasionally returns timestamps like '2024-05-10T00:00:00'
    recent_iso = (datetime.now() - timedelta(days=10)).strftime("%Y-%m-%dT00:00:00")
    assert dv._should_drop_for_release_window(recent_iso, "Recent ISO") is False


# ----------------------- auto_add_to_radarr ---------------------------------

def _ok_response(radarr_id: int = 12345) -> APIResponse:
    return APIResponse(success=True, data={"id": radarr_id, "title": "x"}, status_code=201)


def test_auto_add_disabled_by_default(mocked_discovarr_instance: Discovarr):
    dv = mocked_discovarr_instance
    dv.auto_add_to_radarr = False
    dv.auto_media_save = True
    dv.radarr_enabled = True
    dv.radarr.add_media = MagicMock(return_value=_ok_response())

    dv._auto_add_to_radarr_if_enabled(title="The Matrix", media_type="movie", tmdb_id=603)

    dv.radarr.add_media.assert_not_called()


def test_auto_add_requires_auto_media_save(mocked_discovarr_instance: Discovarr):
    dv = mocked_discovarr_instance
    dv.auto_add_to_radarr = True
    dv.auto_media_save = False  # this gate dominates
    dv.radarr_enabled = True
    dv.radarr.add_media = MagicMock(return_value=_ok_response())

    dv._auto_add_to_radarr_if_enabled(title="The Matrix", media_type="movie", tmdb_id=603)

    dv.radarr.add_media.assert_not_called()


def test_auto_add_skips_tv(mocked_discovarr_instance: Discovarr):
    dv = mocked_discovarr_instance
    dv.auto_add_to_radarr = True
    dv.auto_media_save = True
    dv.radarr_enabled = True
    dv.radarr.add_media = MagicMock(return_value=_ok_response())

    dv._auto_add_to_radarr_if_enabled(title="Breaking Bad", media_type="tv", tmdb_id=1396)

    dv.radarr.add_media.assert_not_called()


def test_auto_add_fires_for_movie(mocked_discovarr_instance: Discovarr):
    dv = mocked_discovarr_instance
    dv.auto_add_to_radarr = True
    dv.auto_media_save = True
    dv.radarr_enabled = True
    dv.radarr_default_quality_profile_id = 7
    dv.radarr_root_dir_path = "/movies"
    dv.radarr.add_media = MagicMock(return_value=_ok_response(radarr_id=99))

    dv._auto_add_to_radarr_if_enabled(title="The Matrix", media_type="movie", tmdb_id=603)

    dv.radarr.add_media.assert_called_once_with(
        tmdb_id=603,
        quality_profile_id=7,
        root_dir_path="/movies",
        monitor=True,
        search_for_movie=True,
    )


def test_auto_add_skips_when_radarr_not_initialized(mocked_discovarr_instance: Discovarr):
    dv = mocked_discovarr_instance
    dv.auto_add_to_radarr = True
    dv.auto_media_save = True
    dv.radarr_enabled = False
    dv.radarr = None

    # Should not raise even with radarr=None
    dv._auto_add_to_radarr_if_enabled(title="The Matrix", media_type="movie", tmdb_id=603)


def test_auto_add_swallows_exceptions(mocked_discovarr_instance: Discovarr):
    dv = mocked_discovarr_instance
    dv.auto_add_to_radarr = True
    dv.auto_media_save = True
    dv.radarr_enabled = True
    dv.radarr.add_media = MagicMock(side_effect=RuntimeError("boom"))

    # Must not propagate - a single failed add must not abort the run
    dv._auto_add_to_radarr_if_enabled(title="The Matrix", media_type="movie", tmdb_id=603)


def test_auto_add_skips_without_tmdb_id(mocked_discovarr_instance: Discovarr):
    dv = mocked_discovarr_instance
    dv.auto_add_to_radarr = True
    dv.auto_media_save = True
    dv.radarr_enabled = True
    dv.radarr.add_media = MagicMock(return_value=_ok_response())

    dv._auto_add_to_radarr_if_enabled(title="The Matrix", media_type="movie", tmdb_id=None)

    dv.radarr.add_media.assert_not_called()
