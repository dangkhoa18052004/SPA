"""Shared validation for credentials; passwords are never normalized."""
import re

from flask import request
from werkzeug.exceptions import BadRequest


def text_field(data, name, maximum=255, *, required=True, strip=True):
    value = data.get(name)
    if value is None and not required:
        return None
    if not isinstance(value, str) or len(value) > maximum:
        raise BadRequest(f'Trường {name} không hợp lệ')
    value = value.strip() if strip else value
    if required and not value:
        raise BadRequest(f'Thiếu trường {name}')
    return value


def json_object():
    data = request.get_json()
    if not isinstance(data, dict):
        raise BadRequest('JSON phải là một object')
    return data


def new_password(value):
    if not isinstance(value, str) or not 12 <= len(value) <= 128:
        raise BadRequest('Mật khẩu mới phải có từ 12 đến 128 ký tự')
    return value


def email_field(data, name='email'):
    value = text_field(data, name, 100).lower()
    if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', value):
        raise BadRequest('Email không hợp lệ')
    return value


def code_field(data, name):
    value = text_field(data, name, 6)
    if not re.fullmatch(r'[0-9]{6}', value):
        raise BadRequest('Mã xác minh phải gồm 6 chữ số')
    return value
