import subprocess
import types

import exporter
import pytest


@pytest.mark.parametrize(
    ("output", "expected"),
    [
        ("64 bytes from 1.1.1.1: icmp_seq=1 ttl=57 time=12.4 ms", 0.0124),
        ("64 bytes from 192.168.1.1: icmp_seq=1 ttl=64 time<1 ms", 0.001),
        ("Destination Host Unreachable", None),
        ("", None),
    ],
)
def test_parse_rtt(output, expected):
    assert exporter.parse_rtt(output) == expected


def test_ping_command_linux():
    assert exporter.ping_command("1.1.1.1", timeout=2) == [
        "ping",
        "-c",
        "1",
        "-W",
        "2",
        "1.1.1.1",
    ]


def test_check_target_erfolg(monkeypatch):
    exporter.PING_UP.clear()
    exporter.PING_RTT.clear()
    exporter.CHECK_DURATION.clear()
    fake_result = types.SimpleNamespace(
        returncode=0, stdout="64 bytes ... time=5.0 ms", stderr=""
    )
    monkeypatch.setattr(exporter.subprocess, "run", lambda *args, **kwargs: fake_result)

    assert exporter.check_target("1.1.1.1") is True
    assert exporter.PING_UP.labels("1.1.1.1")._value.get() == 1
    assert exporter.PING_RTT.labels("1.1.1.1")._value.get() == pytest.approx(0.005)


def test_check_target_timeout(monkeypatch):
    exporter.PING_UP.clear()

    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired(cmd="ping", timeout=2)

    monkeypatch.setattr(exporter.subprocess, "run", timeout)

    assert exporter.check_target("10.255.255.1") is False
    assert exporter.PING_UP.labels("10.255.255.1")._value.get() == 0
