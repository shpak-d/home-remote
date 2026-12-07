"""SQLite persistence. Raw session tokens and PINs never enter the database."""

import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import threading
import time
from pathlib import Path

from .protocol import Settings


def digest(token):
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def secret_hash(value, salt):
    return hashlib.scrypt(
        value.encode("utf-8"),
        salt=salt,
        n=32768,
        r=8,
        p=1,
        maxmem=64 * 1024 * 1024,
        dklen=32,
    )


def csrf(token):
    return hmac.new(token.encode("ascii"), b"home-remote-csrf-v1", "sha256").hexdigest()


def check_csrf(proof, token):
    return (
        type(proof) is str
        and len(proof) == 64
        and proof.isascii()
        and hmac.compare_digest(proof, csrf(token))
    )


class Store:
    def __init__(self, path: Path, clock=time.time):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path, self.clock = path, clock
        self.lock = threading.RLock()
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA busy_timeout=3000")
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS admin (id INTEGER PRIMARY KEY CHECK(id=1), salt BLOB, hash BLOB);
        CREATE TABLE IF NOT EXISTS devices (id TEXT PRIMARY KEY, name TEXT, role TEXT,
            settings TEXT NOT NULL, created REAL, revoked INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS sessions (digest TEXT PRIMARY KEY, device TEXT, expires REAL);
        CREATE TABLE IF NOT EXISTS pins (id INTEGER PRIMARY KEY CHECK(id=1), salt BLOB, hash BLOB,
            expires REAL);
        CREATE TABLE IF NOT EXISTS attempts (scope TEXT PRIMARY KEY, count INTEGER, reset REAL);
        """)
        self.db.commit()
        os.chmod(path, 0o600)

    def create_admin(self, password):
        if not 12 <= len(password) <= 256:
            raise ValueError("passphrase must have 12..256 characters")
        salt = secrets.token_bytes(16)
        encoded = secret_hash(password, salt)
        with self.lock, self.db:
            if self.db.execute("SELECT 1 FROM admin").fetchone():
                raise ValueError("administrator already exists")
            self.db.execute("INSERT INTO admin VALUES(1,?,?)", (salt, encoded))

    def check_admin(self, password):
        with self.lock:
            row = self.db.execute("SELECT salt,hash FROM admin").fetchone()
        # Equal hashing cost when no administrator exists.
        encoded = secret_hash(password, row["salt"] if row else bytes(16))
        return row is not None and hmac.compare_digest(encoded, row["hash"])

    def allowed_attempt(self, address):
        now = self.clock()
        with self.lock, self.db:
            self.db.execute("DELETE FROM attempts WHERE reset<=?", (now,))
            for scope, limit in ((f"ip:{address}", 5), ("global", 30)):
                row = self.db.execute(
                    "SELECT count FROM attempts WHERE scope=?", (scope,)
                ).fetchone()
                if row and row["count"] >= limit:
                    return False
            for scope in (f"ip:{address}", "global"):
                self.db.execute(
                    "INSERT INTO attempts VALUES(?,1,?) ON CONFLICT(scope) DO UPDATE "
                    "SET count=count+1",
                    (scope, now + 300),
                )
        return True

    def issue(self, name, role, lifetime):
        with self.lock, self.db:
            return self._issue_locked(name, role, lifetime)

    def _issue_locked(self, name, role, lifetime):
        """Caller owns the lock and transaction, including PIN consumption."""
        device, token = secrets.token_hex(16), secrets.token_urlsafe(32)
        now = self.clock()
        self.db.execute("DELETE FROM sessions WHERE expires<=?", (now,))
        self.db.execute(
            "UPDATE devices SET revoked=1 WHERE id NOT IN (SELECT device FROM sessions)"
        )
        if (
            self.db.execute("SELECT count(*) FROM devices WHERE revoked=0").fetchone()[
                0
            ]
            >= 64
        ):
            raise ValueError("device limit")
        self.db.execute(
            "INSERT INTO devices VALUES(?,?,?,?,?,0)",
            (device, name, role, Settings().model_dump_json(), now),
        )
        self.db.execute(
            "INSERT INTO sessions VALUES(?,?,?)",
            (digest(token), device, now + lifetime),
        )
        return token

    def session(self, token):
        if not token or len(token) > 128 or not token.isascii():
            return None
        with self.lock:
            row = self.db.execute(
                "SELECT d.*,s.expires FROM sessions s JOIN devices d "
                "ON d.id=s.device WHERE s.digest=? AND s.expires>? AND d.revoked=0",
                (digest(token), self.clock()),
            ).fetchone()
            return dict(row) if row else None

    def new_pin(self):
        pin = f"{secrets.randbelow(100_000_000):08d}"
        salt = secrets.token_bytes(16)
        encoded = secret_hash(pin, salt)
        with self.lock, self.db:
            self.db.execute(
                "INSERT OR REPLACE INTO pins VALUES(1,?,?,?)",
                (salt, encoded, self.clock() + 120),
            )
        return pin

    def consume_pin(self, pin, name, lifetime):
        with self.lock:
            row = self.db.execute("SELECT * FROM pins WHERE id=1").fetchone()
        # KDF runs on the authentication executor, without blocking SQLite readers.
        encoded = secret_hash(pin, row["salt"] if row else bytes(16))
        if not row or not hmac.compare_digest(encoded, row["hash"]):
            return None
        with self.lock, self.db:
            # Compare-and-delete identifies this exact PIN generation. The write
            # transaction serializes competing Store instances as well as threads.
            # Recheck expiry AFTER hashing; replacement/consumption must also win.
            removed = self.db.execute(
                "DELETE FROM pins WHERE id=1 AND salt=? AND hash=? AND expires=? AND expires>?",
                (row["salt"], row["hash"], row["expires"], self.clock()),
            )
            if removed.rowcount != 1:
                return None
            # Failure to issue a session rolls back consumption in the same transaction.
            return self._issue_locked(name, "controller", lifetime)

    def settings(self, device, settings=None, name=None):
        with self.lock, self.db:
            if settings is not None:
                self.db.execute(
                    "UPDATE devices SET settings=? WHERE id=?",
                    (settings.model_dump_json(), device),
                )
            if name is not None:
                self.db.execute("UPDATE devices SET name=? WHERE id=?", (name, device))
            row = self.db.execute(
                "SELECT name,settings FROM devices WHERE id=?", (device,)
            ).fetchone()
        return {"name": row["name"], "settings": json.loads(row["settings"])}

    def devices(self):
        with self.lock:
            return [
                dict(r)
                for r in self.db.execute(
                    "SELECT id,name,role,created,revoked FROM devices ORDER BY created"
                )
            ]

    def revoke(self, device):
        with self.lock, self.db:
            self.db.execute("UPDATE devices SET revoked=1 WHERE id=?", (device,))
            self.db.execute("DELETE FROM sessions WHERE device=?", (device,))

    def logout(self, token):
        with self.lock, self.db:
            self.db.execute("DELETE FROM sessions WHERE digest=?", (digest(token),))

    def healthy(self):
        with self.lock:
            return self.db.execute("SELECT 1").fetchone()[0] == 1

    def backup(self, destination):
        target = sqlite3.connect(destination)
        try:
            with self.lock:
                self.db.backup(target)
        finally:
            target.close()
        os.chmod(destination, 0o600)

    def close(self):
        with self.lock:
            self.db.close()
