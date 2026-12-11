"""Validate the GitHub Actions workflows and deployment files.

Checks that PyYAML alone can catch, plus the cross-file rules this repo relies
on. Run locally with the project venv:

    .\\venv\\Scripts\\python.exe dev\\check_workflows.py

Not imported by the bot; dev tooling only.
"""
from __future__ import annotations

import io
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"


class StrictLoader(yaml.SafeLoader):
    """SafeLoader that refuses duplicate mapping keys.

    GitHub rejects a workflow with a repeated key (e.g. two `push:` blocks) and
    PyYAML would otherwise silently keep the last one.
    """


def _no_duplicates(loader, node, deep=False):
    mapping = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in mapping:
            raise yaml.constructor.ConstructorError(
                "while constructing a mapping",
                node.start_mark,
                f"duplicate key {key!r}",
                key_node.start_mark,
            )
        mapping[key] = loader.construct_object(value_node, deep=deep)
    return mapping


StrictLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _no_duplicates)

errors: list[str] = []
warnings: list[str] = []


def fail(msg: str) -> None:
    errors.append(msg)


def warn(msg: str) -> None:
    warnings.append(msg)


def load(path: Path):
    try:
        with io.open(path, "r", encoding="utf-8") as fh:
            return yaml.load(fh, Loader=StrictLoader)  # noqa: S506 - local files
    except Exception as exc:  # noqa: BLE001
        fail(f"{path.relative_to(ROOT)}: YAML parse error: {exc}")
        return None


# --------------------------------------------------------------------------- #
# 1. Workflow structure
# --------------------------------------------------------------------------- #
def check_workflow(path: Path) -> None:
    doc = load(path)
    if not isinstance(doc, dict):
        fail(f"{path.name}: top level must be a mapping")
        return
    rel = path.relative_to(ROOT)

    # PyYAML resolves the bare key `on` to the boolean True (YAML 1.1).
    if "on" not in doc and True not in doc:
        fail(f"{rel}: missing `on:` trigger")
    if "jobs" not in doc or not isinstance(doc.get("jobs"), dict):
        fail(f"{rel}: missing `jobs:`")
        return

    for jid, job in doc["jobs"].items():
        if not isinstance(job, dict):
            fail(f"{rel}: job {jid!r} is not a mapping")
            continue
        if "runs-on" not in job:
            fail(f"{rel}: job {jid!r} has no runs-on")
        steps = job.get("steps")
        if not isinstance(steps, list) or not steps:
            fail(f"{rel}: job {jid!r} has no steps")
            continue
        for idx, step in enumerate(steps):
            if not isinstance(step, dict):
                fail(f"{rel}: {jid}[{idx}] step is not a mapping")
                continue
            if "uses" not in step and "run" not in step:
                fail(f"{rel}: {jid}[{idx}] needs `uses:` or `run:`")
            if "uses" in step and "run" in step:
                fail(f"{rel}: {jid}[{idx}] has both `uses:` and `run:`")
            action = step.get("uses", "")
            if action and "@" not in action and not action.startswith("./"):
                fail(f"{rel}: {jid}[{idx}] action {action!r} is not version-pinned")
    print(f"  ok  {rel}")


# --------------------------------------------------------------------------- #
# 2. Deployment files
# --------------------------------------------------------------------------- #
def check_line_endings() -> None:
    patterns = ("*.sh", "*.yml", "*.yaml")
    for pattern in patterns:
        for path in ROOT.rglob(pattern):
            if any(part in {".git", "venv", ".venv-lora", "node_modules"} for part in path.parts):
                continue
            raw = path.read_bytes()
            if b"\r" in raw:
                fail(f"{path.relative_to(ROOT)}: contains CR - bash on Linux will fail")
    print("  ok  line endings")


def check_shell_syntax() -> None:
    path = ROOT / "brain" / "gateway" / "docker" / "deploy_remote.sh"
    text = path.read_text(encoding="utf-8")
    if not text.startswith("#!/usr/bin/env bash"):
        fail(f"{path.relative_to(ROOT)}: missing bash shebang")
    # Cheap structural check: balanced if/fi, for/done, case/esac.
    for opener, closer in (("if", "fi"), ("for", "done"), ("case", "esac")):
        opened = len(re.findall(rf"^\s*{opener}\s", text, re.M))
        closed = len(re.findall(rf"^\s*{closer}\s*$", text, re.M))
        if opened != closed:
            warn(f"deploy_remote.sh: {opener} count {opened} != {closer} count {closed}")
    print("  ok  deploy_remote.sh structure")


def check_compose() -> None:
    base = ROOT / "brain" / "gateway" / "docker"
    for name in ("docker-compose.yml", "docker-compose.tls.yml", "docker-compose.ghcr.yml"):
        doc = load(base / name)
        if doc is None:
            continue
        services = doc.get("services") or {}
        # docker-compose.tls.yml is an overlay: it deliberately has no project
        # name and no volume section, and compose inherits both from the base.
        if name != "docker-compose.tls.yml":
            if doc.get("name") != "patternbot-wa":
                fail(f"{name}: project name must stay 'patternbot-wa' (volume identity)")
            if "wa_js_session" not in (doc.get("volumes") or {}):
                fail(f"{name}: wa_js_session volume must be declared")
        print(f"  ok  {name} ({', '.join(services)})")

    ghcr = load(base / "docker-compose.ghcr.yml") or {}
    ghcr_services = ghcr.get("services") or {}
    if "build" in ghcr_services.get("gateway", {}):
        fail("docker-compose.ghcr.yml must not build; it must pull images")
    for svc in ("gateway", "wa-js"):
        image = str(ghcr_services.get(svc, {}).get("image", ""))
        if "ghcr.io" not in image or "${WA_TAG" not in image:
            fail(f"docker-compose.ghcr.yml: {svc} image must be a ghcr.io tag with ${{WA_TAG}}")

    base_services = (load(base / "docker-compose.yml") or {}).get("services") or {}
    for svc in ("gateway", "wa-js"):
        b = base_services.get(svc, {})
        g = ghcr_services.get(svc, {})
        for key in ("env_file", "volumes", "ports", "networks", "security_opt", "cap_drop"):
            if b.get(key) != g.get(key):
                warn(f"{svc}.{key} differs between docker-compose.yml and the ghcr overlay")


# --------------------------------------------------------------------------- #
# 3. Workflow-specific rules
# --------------------------------------------------------------------------- #
def check_deploy_flow() -> None:
    doc = load(WORKFLOWS / "deploy.yml") or {}
    triggers = doc.get("on") or doc.get(True) or {}
    if isinstance(triggers, dict):
        push = triggers.get("push") or {}
        if "tags" not in push:
            fail("deploy.yml: push needs a `tags` filter so releases deploy")
        if "paths" not in push:
            warn("deploy.yml: no `paths` filter - every master push redeploys")
    else:
        fail("deploy.yml: `on` must be a mapping")

    text = (WORKFLOWS / "deploy.yml").read_text(encoding="utf-8")
    for secret in ("DEPLOY_HOST", "DEPLOY_USER", "DEPLOY_SSH_KEY"):
        if f"secrets.{secret}" not in text:
            fail(f"deploy.yml: {secret} is never referenced")

    deploy = (doc.get("jobs") or {}).get("deploy") or {}
    if "environment" not in deploy:
        warn("deploy.yml: deploy job has no `environment:` (no manual approval gate)")
    if "needs" not in deploy:
        fail("deploy.yml: deploy must depend on the build job")
    build = (doc.get("jobs") or {}).get("build") or {}
    perms = build.get("permissions") or {}
    if perms.get("packages") != "write":
        fail("deploy.yml: build job needs `packages: write` to push to GHCR")

    if "group: deploy-notifications" not in text:
        warn("deploy.yml: no concurrency group on deploys")
    if "cancel-in-progress: false" not in text:
        warn("deploy.yml: deploys should never cancel in progress")

    print("  ok  deploy.yml rules")


def main() -> int:
    print("checking workflows")
    if not WORKFLOWS.is_dir():
        fail(".github/workflows is missing")
    else:
        for path in sorted(WORKFLOWS.glob("*.yml")) + sorted(WORKFLOWS.glob("*.yaml")):
            check_workflow(path)

    print("checking deploy files")
    check_line_endings()
    check_shell_syntax()
    check_compose()
    check_deploy_flow()

    if warnings:
        print("\nwarnings:")
        for item in warnings:
            print(f"  ! {item}")
    if errors:
        print("\nerrors:")
        for item in errors:
            print(f"  x {item}")
        return 1
    print("\nall checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
