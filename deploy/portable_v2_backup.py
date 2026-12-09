"""Re-encrypt a verified V2 DPAPI archive as a portable OpenPGP backup."""
import argparse
import getpass
import hashlib
import hmac
import secrets
import sys
import tempfile
import warnings
from pathlib import Path
from uuid import uuid4

from backup_v2_windows import ROOT, dpapi, protect_directory, run


def phrase_for(operator_prompt):
    if not operator_prompt:
        return secrets.token_urlsafe(48).encode("ascii")
    if not sys.stdin.isatty():
        raise ValueError
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        first = getpass.getpass("Portable backup passphrase: ").encode()
        second = getpass.getpass("Confirm passphrase: ").encode()
    if len(first) < 24 or b"\n" in first or b"\r" in first or not hmac.compare_digest(first, second):
        raise ValueError
    return first


def export(args):
    backups = (ROOT / ".local" / "v2-backups").resolve(strict=True)
    source = Path(args.archive).resolve(strict=True)
    if not source.is_relative_to(backups) or source.name != "application.pgcustom.dpapi":
        raise ValueError
    ciphertext = source.read_bytes()
    expected = source.with_name("sha256.txt").read_text(encoding="ascii").strip()
    if not hmac.compare_digest(hashlib.sha256(ciphertext).hexdigest(), expected):
        raise ValueError
    archive = dpapi(ciphertext, "Unprotect")
    if not archive.startswith(b"PGDMP"):
        raise ValueError
    phrase = phrase_for(args.prompt)
    key = uuid4().hex
    with tempfile.TemporaryDirectory(prefix="openpgp-", dir=backups) as work:
        protect_directory(Path(work))
        base = [args.gpg, "--no-options", "--homedir", ".", "--batch", "--no-tty",
                "--no-symkey-cache", "--pinentry-mode", "loopback",
                "--passphrase-fd", "0", "--output", "-"]
        gpg_path = Path(args.gpg)
        conf = "gpgconf.exe" if gpg_path.suffix == ".exe" else "gpgconf"
        try:
            encrypted = run([*base, "--symmetric", "--cipher-algo", "AES256", "--s2k-mode", "3",
                             "--s2k-digest-algo", "SHA512"], data=phrase + b"\n" + archive, cwd=work)
            recovered = run([*base, "--decrypt"], data=phrase + b"\n" + encrypted, cwd=work)
        finally:
            run([str(gpg_path.with_name(conf)), "--homedir", ".", "--kill", "gpg-agent"], cwd=work)
    if not hmac.compare_digest(hashlib.sha256(recovered).digest(), hashlib.sha256(archive).digest()):
        raise ValueError
    if not run([args.pg_restore, "--list"], data=recovered):
        raise ValueError
    if not args.prompt:
        keys = (ROOT / ".local" / "v2-recovery-keys").resolve()
        if keys.parent != backups.parent:
            raise ValueError
        keys.mkdir(exist_ok=True)
        protect_directory(keys)
        with (keys / f"{key}.dpapi").open("xb") as output:
            output.write(dpapi(phrase, "Protect"))
    destination = source.with_name(f"portable-{key}.pgcustom.gpg")
    with destination.open("xb") as output:
        output.write(encrypted)
    destination.with_suffix(".gpg.sha256").write_text(hashlib.sha256(encrypted).hexdigest() + "\n", encoding="ascii")
    print(f"Portable AES-256 backup and matching decrypted archive verified: {destination.relative_to(ROOT)}.")
    if not args.prompt:
        print("Recovery passphrase is stored separately under the current Windows profile.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("archive")
    cli.add_argument("--gpg", default="gpg")
    cli.add_argument("--pg-restore", default="pg_restore")
    cli.add_argument("--prompt", action="store_true", help="Use a privately entered recovery passphrase")
    try:
        export(cli.parse_args())
    except (Exception, KeyboardInterrupt) as exc:
        print(f"Portable backup failed ({type(exc).__name__}).")
        sys.exit(1)
