"""Publish the coordinated hardening release using a file allowlist."""
import hashlib
import argparse
import subprocess
import tarfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
SSH = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", "harness"]
PATHS = [
    "backend/app/main.py",
    "backend/app/models.py",
    "backend/app/routers/admin/system.py",
    "backend/app/routers/auth.py",
    "backend/app/schemas.py",
    "backend/app/services/cleanup.py",
    "backend/app/services/login_security.py",
    "backend/app/services/permissions.py",
    "backend/tests/test_api.py",
    "backend/tests/test_maintenance.py",
    "backend/tests/test_session_security.py",
    "frontend/nginx.conf",
    "frontend/package.json",
    "frontend/package-lock.json",
    "frontend/public/avatar-placeholder.png",
    "frontend/src/layouts/WorkspaceLayout.vue",
    "frontend/src/utils/avatarFallback.js",
    "frontend/src/views/admin/AdminRolesView.vue",
    "frontend/src/views/DashboardView.vue",
    "frontend/src/views/LoginView.vue",
    "frontend/src/views/SettingsView.vue",
    "docker-compose.offline.yml",
    "docker-compose.public.yml",
    "ops/frontend-release/deploy.sh",
    "ops/frontend-release/release.py",
    "ops/frontend-release/test_release_guards.py",
]
MFA_PATHS = [
    "backend/app/main.py", "backend/app/models.py", "backend/app/schemas.py",
    "backend/app/routers/auth.py", "backend/app/routers/mfa.py",
    "backend/app/routers/session_security.py", "backend/app/services/cleanup.py",
    "backend/app/services/mfa.py", "backend/tests/test_mfa.py",
    "frontend/package.json", "frontend/package-lock.json",
    "frontend/src/components/AccountMfaPanel.vue", "frontend/src/views/AccountSecurityView.vue",
    "frontend/src/views/LoginView.vue",
]
PASSKEY_PATHS = [
    "backend/requirements.txt", "backend/app/main.py", "backend/app/models.py",
    "backend/app/routers/auth.py", "backend/app/routers/passkeys.py",
    "backend/app/routers/admin/users.py", "backend/app/services/cleanup.py",
    "frontend/package.json", "frontend/package-lock.json",
    "frontend/src/components/AccountMfaPanel.vue", "frontend/src/components/AccountPasskeysPanel.vue",
    "frontend/src/utils/passkeys.js", "frontend/src/views/AccountSecurityView.vue",
    "frontend/src/views/LoginView.vue", "frontend/src/views/admin/AdminUsersView.vue",
]


def main():
    parser = argparse.ArgumentParser()
    profiles = parser.add_mutually_exclusive_group()
    profiles.add_argument("--mfa", action="store_true", help="publish the tested authenticator release")
    profiles.add_argument("--passkeys", action="store_true", help="publish the tested passkey release")
    args = parser.parse_args()
    profile = "passkeys" if args.passkeys else "mfa" if args.mfa else "hardening"
    paths = {"passkeys": PASSKEY_PATHS, "mfa": MFA_PATHS, "hardening": PATHS}[profile]
    tz = timezone(timedelta(hours=8))
    release = datetime.now(tz).strftime("%Y%m%d-%H%M%S")
    work = ROOT / ".deploy-work" / "security-release" / release
    work.mkdir(parents=True)
    remote = "/tmp/harness-security-" + release
    protected = subprocess.check_output(SSH + [
        "cd /app/harness && sha256sum frontend/nginx.conf docker-compose.public.yml docker-compose.offline.yml"
    ], text=True)
    baseline = dict(line.split()[::-1] for line in protected.splitlines())
    if profile != "hardening":
        for name, digest in baseline.items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
    else:
        assert baseline["frontend/nginx.conf"] == "414a761385b225734417546279fd0ee06b0b2b91a0719ab97fb9d7c120f20bf0"
        assert baseline["docker-compose.public.yml"] == "1cbf07a52bd2f58f05c7a1e2f542fd5ed82d8d58ba623dd1b6aca0cfb46156ed"
    (work / "protected-baseline.sha256").write_bytes(protected.encode("ascii"))
    (work / "paths.txt").write_bytes(("\n".join(paths) + "\n").encode("ascii"))
    with tarfile.open(work / "change.tar.gz", "w:gz") as archive, (work / "manifest.sha256").open("wb") as manifest:
        for name in paths:
            path = ROOT / name
            assert path.is_file() and not path.is_symlink(), name
            archive.add(path, arcname=name, recursive=False)
            manifest.write(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {name}\n".encode("ascii"))
    for source in [
        HERE / "deploy.sh", HERE / "verify.py", HERE / "verify_candidate.py",
        HERE / "verify_mfa.py", HERE / "verify_passkeys.py",
        ROOT / "ops" / "frontend-release" / "inspect_release.py",
    ]:
        (work / source.name).write_bytes(source.read_bytes().replace(b"\r\n", b"\n"))
    print(f"Security release {release}", flush=True)
    subprocess.run(SSH + [f"umask 077; mkdir {remote}"], check=True)
    subprocess.run(["scp", "-q", "-o", "BatchMode=yes", *[str(p) for p in work.iterdir()], f"harness:{remote}/"], check=True)
    subprocess.run(SSH + ["bash", f"{remote}/deploy.sh", release, profile], check=True)


if __name__ == "__main__":
    main()
