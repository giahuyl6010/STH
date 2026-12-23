"""Parent-mode password: stored only as a salted PBKDF2 hash."""
import hashlib
import hmac
import os

ITERATIONS = 200_000
MIN_LENGTH = 4


def _derive(password, salt, iterations):
    return hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, iterations)


def make_record(password):
    if not isinstance(password, str) or len(password) < MIN_LENGTH:
        raise ValueError(f'Mật khẩu cần ít nhất {MIN_LENGTH} ký tự.')
    salt = os.urandom(16)
    return {'salt': salt.hex(), 'hash': _derive(password, salt, ITERATIONS).hex(), 'iterations': ITERATIONS}


def has_record(record):
    try:
        bytes.fromhex(record['salt'])
        bytes.fromhex(record['hash'])
        return type(record['iterations']) is int and 1 <= record['iterations'] <= 5_000_000
    except (KeyError, TypeError, ValueError):
        return False


def verify(password, record):
    if not has_record(record) or not isinstance(password, str):
        return False
    expected = bytes.fromhex(record['hash'])
    actual = _derive(password, bytes.fromhex(record['salt']), record['iterations'])
    return hmac.compare_digest(actual, expected)
