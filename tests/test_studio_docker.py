"""Mode Docker explicite : origine publiée, absence de Capella natif et isolation du mode bureau."""
import hashlib
import os
import shutil
import subprocess
import threading
from pathlib import Path

import pytest

from studio.docker_entry import port_public
from studio.server import StudioHTTPServer, arguments
from studio.service import APIError, StudioService
from tests import test_studio_api as api_tests

service = api_tests.service
request = api_tests.request


def test_desktop_remains_loopback_only(service):
    assert service.config()["capabilities"] == {"runtime": "desktop", "capella_native": True}
    with pytest.raises(ValueError):
        StudioHTTPServer(("0.0.0.0", 0), service)
    with pytest.raises(ValueError):
        StudioHTTPServer(("127.0.0.1", 0), service, public_port=18742)
    for args in (["--host", "0.0.0.0"], ["--public-port", "18742"]):
        with pytest.raises(SystemExit):
            arguments(args)


def test_docker_capella_refusal_never_starts_job(service, monkeypatch):
    service.runtime = "docker"
    monkeypatch.setattr(service, "_capella_home", lambda: pytest.fail("No native tools in Docker"))
    config = service.config()
    assert config["capabilities"] == {"runtime": "docker", "capella_native": False}
    assert config["capella"]["installed"] is False and "ZIP" in config["capella"]["message"]
    with pytest.raises(APIError) as error:
        service.validate_capella("deadbeef", {"open": True})
    assert error.value.status == 409 and error.value.code == "capella_unavailable_docker"
    assert service.jobs == {}


def test_docker_public_origin_and_csrf(service):
    service.runtime = "docker"
    server = StudioHTTPServer(("127.0.0.1", 0), service, public_port=18742)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_port}"
    try:
        host = {"Host": "127.0.0.1:18742"}
        assert request(base, "/api/health", headers=host)[0] == 200
        assert request(base, "/api/health", headers={"Host": "localhost:18742"})[0] == 200
        for value in ("evil.example:18742", "127.0.0.1:18741", "localhost:9999"):
            assert request(base, "/api/config", headers={"Host": value})[0] == 403
        token = request(base, "/api/config", headers=host)[1]["csrf_token"]
        assert request(base, "/api/usage-report", {}, host)[0] == 403
        headers = host | {"X-MBSE-Token": token}
        assert request(base, "/api/usage-report", {}, headers | {"Origin": "http://evil.example"})[0] == 403
        assert request(base, "/api/usage-report", {}, headers | {"Sec-Fetch-Site": "cross-site"})[0] == 403
        status, preview = request(base, "/api/usage-report", {}, headers | {"Origin": "http://127.0.0.1:18742"})
        assert status == 200 and preview["report"]["analyses"] == []
        assert request(base, preview["download_url"], headers=host)[1] == preview["report"]
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


@pytest.mark.parametrize("value", ["0", "65536", "-1", "127.0.0.1:80", "80;echo", "True"])
def test_invalid_public_ports_rejected(value):
    with pytest.raises(SystemExit):
        port_public(value)


def test_explicit_docker_arguments_and_runtime(tmp_path):
    parsed = arguments(["--docker", "--host", "0.0.0.0", "--public-port", "18743"])
    assert parsed.docker and parsed.public_port == 18743 and parsed.host == "0.0.0.0"
    with pytest.raises(ValueError):
        StudioService(tmp_path, runtime="server")
    assert port_public("18743") == 18743


@pytest.mark.skipif(os.name == "nt", reason="Lanceur shell macOS/Linux, cmd.exe vérifié séparément")
def test_distribution_launcher_loads_new_package_even_with_existing_image(tmp_path):
    package = tmp_path / "paquet (2) !"
    package.mkdir()
    source = Path(__file__).resolve().parents[1] / "V2/docker"
    for name in ("demarrer-docker.sh", "compose.dist.yaml"):
        shutil.copyfile(source / name, package / name)
    archive = package / "atelier-mbse-v2-image.tar.gz"
    archive.write_bytes(b"new image archive")
    (package / "SHA256SUMS.txt").write_text(hashlib.sha256(archive.read_bytes()).hexdigest()
                                          + "  " + archive.name + "\n")
    commands = tmp_path / "bin"
    commands.mkdir()
    fake = commands / "docker"
    fake.write_text('''#!/bin/sh
case "$*" in
  "info --format "*) echo linux;;
  "info"|"compose version"|"image inspect "*) exit 0;;
  "load -i "*) echo load >> "$LOAD_LOG";;
  "compose -f compose.dist.yaml up "*) exit 0;;
  "compose -f compose.dist.yaml ps -q atelier") echo test-container;;
  "inspect -f "*) echo healthy;;
  *) echo "unexpected command: $*" >&2; exit 1;;
esac
''')
    fake.chmod(0o755)
    log = tmp_path / "loaded.txt"
    env = os.environ | {"PATH": str(commands) + os.pathsep + os.environ.get("PATH", ""),
                        "LOAD_LOG": str(log), "ATELIER_MBSE_NAVIGATEUR": "0"}
    for _ in range(2):
        result = subprocess.run(["sh", str(package / "demarrer-docker.sh")], env=env,
                                capture_output=True, text=True, check=False)
        assert result.returncode == 0, result.stdout + result.stderr
    assert log.read_text().splitlines() == ["load", "load"]
    archive.write_bytes(b"corrupt image archive")
    refused = subprocess.run(["sh", str(package / "demarrer-docker.sh")], env=env,
                             capture_output=True, text=True, check=False)
    assert refused.returncode != 0 and "corrompue" in refused.stderr
    assert log.read_text().splitlines() == ["load", "load"]
