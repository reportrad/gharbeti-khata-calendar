import base64
import unittest

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

from panchanga import signing

from .keys import new_key

TEXT = "gharbeti-khata-calendar 1\nissue 2\n"


class SigningTest(unittest.TestCase):
    def test_a_signature_is_one_more_line_that_the_public_half_can_check(self):
        key = signing.read_key(new_key())
        text, line = signing.split(signing.sign(TEXT, key))

        self.assertEqual(TEXT, text)
        name, signature = line.split(" ")
        self.assertEqual("calendar-1", name)
        public = serialization.load_der_public_key(base64.b64decode(signing.public_key_text(key)))
        public.verify(base64.b64decode(signature), TEXT.encode(), ec.ECDSA(hashes.SHA256()))

    def test_only_the_same_key_and_the_same_text_are_signed(self):
        key, stranger = signing.read_key(new_key()), signing.read_key(new_key())
        signed = signing.sign(TEXT, key)

        self.assertTrue(signing.is_signed_by(signed, key))
        self.assertFalse(signing.is_signed_by(signed, stranger))
        self.assertFalse(signing.is_signed_by(signed.replace("issue 2", "issue 3"), key))
        self.assertFalse(signing.is_signed_by(signed.replace("calendar-1", "calendar-2"), key))
        self.assertFalse(signing.is_signed_by(TEXT, key))
        self.assertFalse(signing.is_signed_by("", key))

    def test_a_key_may_be_pasted_with_spaces_around_it(self):
        pem = new_key()
        signing.read_key(f"\n  {pem}\n\n")
        signing.read_key(pem.replace("\n", "\r\n"))

    def test_anything_else_is_refused_without_repeating_it(self):
        half = new_key()[:80]
        public = signing.read_key(new_key()).public_key().public_bytes(
            serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo).decode()
        for what, secret in {"nothing": "", "half a key": half, "the public half": public, "words": "my secret",
                             "another curve": new_key(ec.SECP384R1)}.items():
            with self.subTest(what), self.assertRaises(signing.WrongKey) as refused:
                signing.read_key(secret)
            for line in filter(None, secret.split("\n")):
                self.assertNotIn(line, str(refused.exception))
