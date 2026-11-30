"""Recette hors ligne du binaire distribué : démarrage, revue humaine, exports réels."""
from __future__ import annotations

import argparse
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
from urllib.request import ProxyHandler, Request, build_opener
import zipfile


def smoke(engine: Path, tools: Path | None = None) -> dict:
    from studio import VERSION
    from studio.native.windows_launcher import prepare_tools

    origin = "http://127.0.0.1:18749"
    opener = build_opener(ProxyHandler({}))
    token = ""

    def request(path, body=None):
        headers = {"Content-Type": "application/json", "X-MBSE-Token": token}
        data = json.dumps(body).encode() if body is not None else None
        with opener.open(Request(origin + path, data=data, headers=headers), timeout=30) as response:
            return json.load(response)

    def job_done(job):
        deadline = time.monotonic() + 180
        while time.monotonic() < deadline:
            state = request("/api/jobs/" + job["job_id"])
            if state["state"] == "done":
                return state
            if state["state"] == "failed":
                raise RuntimeError(state.get("error"))
            time.sleep(0.3)
        raise TimeoutError("Le scénario hors ligne a dépassé trois minutes.")

    with tempfile.TemporaryDirectory(prefix="atelier-smoke-") as temporary:
        root = Path(temporary)
        if tools:
            prepare_tools(tools, root)
        env = {k: v for k, v in os.environ.items() if not k.endswith("API_KEY")}
        env.update(PFE_MBSE_ROOT=str(root), PYTHONNOUSERSITE="1", PYTHONUTF8="1")
        with (root / "engine.log").open("wb") as log:
            process = subprocess.Popen([str(engine), "--port", "18749", "--root", str(root)], cwd=root,
                                       env=env, stdout=log, stderr=log)
        try:
            deadline = time.monotonic() + 90
            while True:
                try:
                    health = request("/api/health")
                    break
                except OSError:
                    if process.poll() is not None or time.monotonic() > deadline:
                        raise RuntimeError((root / "engine.log").read_text(errors="replace")) from None
                    time.sleep(0.3)
            assert health["app"] == "pfe-mbse-studio" and health["ready"]
            assert health["version"] == VERSION
            assert os.path.normcase(str(Path(health["data_root"]).resolve())) == os.path.normcase(str(root.resolve()))
            config = request("/api/config")
            token = config["csrf_token"]
            if tools:
                assert config["capella"]["installed"] and config["capella"]["requirements"]
            prepared = job_done(request("/api/sessions", {"provider": "faux", "case_id": "drone_s2_provisoire"}))
            session_id = prepared["session_id"]
            session = request("/api/sessions/" + session_id)
            assert session["status"] == "awaiting_review", session["status"]
            job_done(request("/api/sessions/" + session_id + "/decision",
                             {"verdict": "accord", "revision": session["revision"]}))
            session = request("/api/sessions/" + session_id)
            assert session["status"] == "exported", session["status"]
            artifacts = {x["name"]: x for x in session["artifacts"]}
            assert {"specification.docx", "modele-capella.zip", "architecture_sa.png"} <= artifacts.keys()
            for name in ("specification.docx", "modele-capella.zip"):
                with (opener.open(origin + artifacts[name]["url"], timeout=15) as response,
                      zipfile.ZipFile(io.BytesIO(response.read())) as archive):
                    assert archive.testzip() is None
                    if name.endswith("docx"):
                        assert "word/document.xml" in archive.namelist()
            result = {"health": health, "session": session_id, "exports": sorted(artifacts),
                      "capella_included": bool(tools)}
            return result
        finally:
            process.terminate()
            process.wait(timeout=15)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine", type=Path)
    parser.add_argument("--tools", type=Path)
    args = parser.parse_args()
    print(json.dumps(smoke(args.engine.resolve(), args.tools.resolve() if args.tools else None),
                     ensure_ascii=False, indent=2))
