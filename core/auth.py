"""Local accounts (spec §8): stdlib scrypt hashes in the graph, in-memory sessions with an 8-hour expiry."""
import hashlib
import hmac
import secrets
import time

from core.common import DomainError, new_id
from core.graph import repository as repo

ROLES = ("technician", "manager")  # manager = records manager: curates reusable knowledge
SESSION_SECONDS = 8 * 3600


def _hash(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=2 ** 14, r=8, p=1).hex()


def create_user(db, username, password, role):
    if role not in ROLES:
        raise ValueError(role)
    if len(password) < 8:
        raise DomainError("invalid", "Passwords need at least 8 characters.")
    salt = secrets.token_bytes(16)
    db.write(lambda c: repo.create(c, "User", new_id(), username=username, role=role, salt=salt.hex(),
                                   password_hash=_hash(password, salt)))


def disable_user(db, username):
    """Turn an account off: it can no longer sign in. Accounts are changed with the server stopped, and sessions live
    in the server's memory, so the restart also ends every session the account had."""
    if not db.query("MATCH (u:User {username: $u}) RETURN u.id AS id", {"u": username}):
        raise DomainError("not_found", "There is no such account.")
    db.write(lambda c: c.execute("MATCH (u:User {username: $u}) SET u.disabled = true", {"u": username}))


class Sessions:
    def __init__(self):
        self._s = {}

    def login(self, db, username, password):
        rows = db.query("MATCH (u:User {username: $u}) RETURN properties(u) AS u", {"u": username})
        u = rows[0]["u"] if rows else None
        # compare against a dummy hash when the user is unknown so timing does not reveal valid names
        expected = u["password_hash"] if u else _hash("x", b"0" * 16)
        got = _hash(password, bytes.fromhex(u["salt"]) if u else b"0" * 16)
        if not u or not hmac.compare_digest(expected, got) or u.get("disabled"):
            raise DomainError("forbidden", "The username or password is not correct.")
        token = secrets.token_urlsafe(32)
        self._s[token] = ({"username": u["username"], "role": u["role"]}, time.time() + SESSION_SECONDS)
        return token

    def actor(self, token):
        entry = self._s.get(token or "")
        if not entry or entry[1] < time.time():
            self._s.pop(token or "", None)
            raise DomainError("forbidden", "Please sign in again.")
        return entry[0]

    def logout(self, token):
        self._s.pop(token or "", None)
