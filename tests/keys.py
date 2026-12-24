"""Keys made fresh for each run and thrown away. Never put a real one in this repository."""
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec


def new_key(curve=ec.SECP256R1) -> str:
    """A private key as the key maker page writes it."""
    return ec.generate_private_key(curve()).private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()).decode()
