"""Unit tests for BaseLeanLSPClient."""

import threading
from collections import deque
from io import BytesIO

import pytest

from leanclient.base_client import BaseLeanLSPClient, _server_command


@pytest.mark.unit
def test_server_command_formats_options() -> None:
    assert _server_command(
        {
            "pp.universes": "true",
            "maxHeartbeats": 200000,
            "autoImplicit": False,
        }
    ) == [
        "lake",
        "serve",
        "--",
        "-Dserver.reportDelayMs=0",
        "-DautoImplicit=false",
        "-DmaxHeartbeats=200000",
        "-Dpp.universes=true",
    ]


@pytest.mark.unit
def test_server_command_formats_arguments_before_options() -> None:
    assert _server_command({"autoImplicit": False}, ["--root=/tmp/theory"]) == [
        "lake",
        "serve",
        "--",
        "--root=/tmp/theory",
        "-Dserver.reportDelayMs=0",
        "-DautoImplicit=false",
    ]


@pytest.mark.unit
@pytest.mark.parametrize("argument", ["", "bad\x00arg"])
def test_server_command_rejects_invalid_arguments(argument: str) -> None:
    with pytest.raises(ValueError, match="server arguments"):
        _server_command(server_arguments=[argument])


@pytest.mark.unit
@pytest.mark.parametrize("name", ["", " bad", "bad ", "bad name", "bad=name"])
def test_server_command_rejects_invalid_names(name: str) -> None:
    with pytest.raises(ValueError, match="server option names"):
        _server_command({name: True})


@pytest.mark.unit
def test_server_command_rejects_invalid_values() -> None:
    with pytest.raises(TypeError, match="must have a bool, int, or str value"):
        _server_command({"option": object()})  # type: ignore[dict-item]


@pytest.mark.unit
def test_server_command_allows_report_delay_override() -> None:
    command = _server_command({"server.reportDelayMs": 100})
    assert command.count("-Dserver.reportDelayMs=100") == 1
    assert "-Dserver.reportDelayMs=0" not in command


@pytest.mark.unit
@pytest.mark.slow
def test_initial_build(test_project_dir):
    """Test BaseLeanLSPClient initialization with initial build."""
    lsp = BaseLeanLSPClient(test_project_dir, initial_build=True)
    lsp.close()


@pytest.mark.unit
def test_get_env_as_dict(base_client):
    """Test getting environment variables as dictionary."""
    env = base_client.get_env()

    expected_keys = [
        "ELAN",
        "ELAN_HOME",
        "ELAN_TOOLCHAIN",
        "LAKE",
        "LAKE_ARTIFACT_CACHE",
        "LAKE_CACHE_ARTIFACT_ENDPOINT",
        "LAKE_CACHE_DIR",
        "LAKE_CACHE_KEY",
        "LAKE_CACHE_REVISION_ENDPOINT",
        "LAKE_CACHE_SERVICE",
        "LAKE_CONFIG",
        "LAKE_HOME",
        "LAKE_NO_CACHE",
        "LAKE_PKG_URL_MAP",
        "LD_LIBRARY_PATH",
        "LEAN",
        "LEAN_AR",
        "LEAN_CC",
        "LEAN_GITHASH",
        "LEAN_PATH",
        "LEAN_SRC_PATH",
        "LEAN_SYSROOT",
        "PATH",
    ]
    assert sorted(list(env.keys())) == sorted(expected_keys)


@pytest.mark.unit
def test_get_env_as_string(base_client):
    """Test getting environment variables as string."""
    env = base_client.get_env(return_dict=False)
    assert isinstance(env, str)
    assert "LEAN=" in env or "ELAN=" in env


@pytest.mark.unit
def test_get_recent_stderr_returns_bounded_tail() -> None:
    client = object.__new__(BaseLeanLSPClient)
    client._stderr_lines = deque(["first", "second", "third"], maxlen=100)
    client._stderr_lock = threading.Lock()

    assert client._get_recent_stderr(max_lines=2) == "second\nthird"


@pytest.mark.unit
def test_get_recent_stderr_rejects_empty_limit() -> None:
    client = object.__new__(BaseLeanLSPClient)
    client._stderr_lines = deque(maxlen=100)
    client._stderr_lock = threading.Lock()

    with pytest.raises(ValueError, match="max_lines must be at least 1"):
        client._get_recent_stderr(max_lines=0)


@pytest.mark.unit
def test_read_stderr_loop_retains_decoded_lines() -> None:
    client = object.__new__(BaseLeanLSPClient)
    client.stderr = BytesIO(b"first line\nsecond line\n")
    client._stderr_lines = deque(maxlen=100)
    client._stderr_lock = threading.Lock()

    client._read_stderr_loop(threading.Event())

    assert client._get_recent_stderr() == "first line\nsecond line"
