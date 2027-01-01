"""Shared fixtures for tests/report/session/."""

from unittest.mock import MagicMock, patch

import pytest

from report import session
from report.session import parser
from report.shared.notice import Notice

from . import _builders


@pytest.fixture
def session_client():
    return MagicMock(bucket="bucket")


@pytest.fixture
def notice():
    return Notice()


@pytest.fixture
def store(notice):
    with patch("report.session.store.boto3"):
        store = session.Store("table", notice=notice)
    store.table = MagicMock()
    return store


@pytest.fixture
def stage_session_logs(session_client):
    """Return a callable that stages the given entries on `session_client` as session files keyed by S3 key."""

    def _stage(files, repo="repo"):
        session_client.list_session_objects.return_value = [
            {"Key": key, "Size": len(_builders.jsonl(*files[key]))}
            for key in sorted(files)
        ]
        session_client.read_repo_name.return_value = repo
        session_client.iter_session_lines.side_effect = lambda key: _builders.jsonl(
            *files[key]
        ).splitlines()
        return session_client

    return _stage


@pytest.fixture
def stub_session_log(stage_session_logs):
    """Return a callable that stages the given entries on `session_client` as one session file."""

    def _stub(*entries, repo="repo"):
        return stage_session_logs({_builders.SESSION_KEY: entries}, repo=repo)

    return _stub


@pytest.fixture
def run_parser(stub_session_log):
    """Return a callable that parses the given session log entries as a single session file."""

    def _run(*entries, repo="repo"):
        return parser.SessionLogParser().build_items(
            stub_session_log(*entries, repo=repo), _builders.SESSION_KEY
        )

    return _run
