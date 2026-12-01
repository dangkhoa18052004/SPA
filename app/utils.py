import secrets

def generate_code(n=6):
    """Sinh mã OTP dạng chuỗi chữ số (6 chữ số)"""
    return ''.join(secrets.choice('0123456789') for _ in range(n))
