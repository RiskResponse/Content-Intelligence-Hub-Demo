"""Tests for src/auth.py"""
import pytest
import os
import bcrypt


def _is_bcrypt_hash(value: str) -> bool:
    return value.startswith("$2b$") or value.startswith("$2a$")
