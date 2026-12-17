"""
Создаёт самоподписанный сертификат и приватный ключ для TLS

Запуск один раз перед первым запуском сервера:
    python -m tools.gen_cert

server.key - приватный ключ, есть ТОЛЬКО у сервера, никому не передаётся
server.crt - сертификат с открытым ключом, его копия нужна клиенту,
             чтобы проверить, что он говорит именно с нашим сервером

Самоподписанный значит, что сертификат подписан своим же ключом,
а не центром сертификации (CA), как у настоящих сайтов
Для проекта это нормально: клиент заранее знает наш сертификат и доверяет только ему
"""

import datetime
import ipaddress
import os

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

VALID_DAYS = 365


def generate_cert(cert_path, key_path):
    # 1. пара ключей RSA 2048 бит: приватный и открытый
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    # 2. имя владельца сертификата, для самоподписанного это и издатель
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])

    # 3. SAN (Subject Alternative Name): адреса, для которых сертификат действителен
    # клиент проверит, что адрес сервера совпадает с одним из них
    san = x509.SubjectAlternativeName([
        x509.DNSName("localhost"),
        x509.IPAddress(ipaddress.ip_address("127.0.0.1")),
    ])

    now = datetime.datetime.now(datetime.timezone.utc)

    # 4. собираем сертификат и подписываем его своим приватным ключом
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now)
        .not_valid_after(now + datetime.timedelta(days=VALID_DAYS))
        .add_extension(san, critical=False)
        .sign(key, hashes.SHA256())
    )

    # 5. сохраняем в формате PEM (обычный текстовый формат ключей и сертификатов)
    folder = os.path.dirname(cert_path)
    if folder:
        os.makedirs(folder, exist_ok=True)

    with open(key_path, "wb") as f:
        f.write(key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.TraditionalOpenSSL,
            encryption_algorithm=serialization.NoEncryption(),
        ))
    # права 600: читать ключ может только владелец файла (работает в Linux)
    os.chmod(key_path, 0o600)

    with open(cert_path, "wb") as f:
        f.write(cert.public_bytes(serialization.Encoding.PEM))


if __name__ == "__main__":
    from common.config import Config

    config = Config()
    generate_cert(config.cert_file, config.key_file)
    print(f"Certificate: {config.cert_file}")
    print(f"Private key: {config.key_file}")
    print("Copy the certificate (NOT the key) to the client computer")
