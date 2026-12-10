
from django.test import SimpleTestCase

from rest_framework.exceptions import ValidationError

from .serializers import RegisterSerializer
from .settings_serializers import (
    ChangeUsernameSerializer,
)

from .validators import validate_account_username


class UsernameValidationTests(SimpleTestCase):

    def test_standard_username(self):

        self.assertEqual(
            validate_account_username("explorer"),
            "explorer",
        )

    def test_unicode_username(self):

        self.assertEqual(
            validate_account_username("Écrivain"),
            "Écrivain",
        )

    def test_surrounding_spaces_removed(self):

        self.assertEqual(
            validate_account_username(" explorer "),
            "explorer",
        )

    def test_unicode_normalization(self):

        self.assertEqual(
            validate_account_username("Ｅｘｐｌｏｒｅｒ"),
            "Explorer",
        )

    def test_empty_username_rejected(self):

        with self.assertRaises(ValidationError):

            validate_account_username(" ")

    def test_at_sign_rejected(self):

        with self.assertRaises(ValidationError):

            validate_account_username(
                "explorer@example",
            )

    def test_normalized_at_sign_rejected(self):

        with self.assertRaises(ValidationError):

            validate_account_username(
                "explorer＠example",
            )

    def test_internal_spaces_rejected(self):

        with self.assertRaises(ValidationError):

            validate_account_username(
                "invalid username",
            )

    def test_invalid_character_rejected(self):

        with self.assertRaises(ValidationError):

            validate_account_username(
                "explorer!",
            )

    def test_username_too_long_rejected(self):

        with self.assertRaises(ValidationError):

            validate_account_username(
                "a" * 151,
            )

    def test_normalization_cannot_bypass_length(self):

        # Le caractère ligature ﬃ est normalisé
        # en trois caractères : ffi.

        with self.assertRaises(ValidationError):

            validate_account_username(
                "ﬃ" * 51,
            )

    def test_registration_rejects_invalid_username(self):

        serializer = RegisterSerializer()

        with self.assertRaises(ValidationError):

            serializer.validate_username(
                "explorer＠example",
            )

    def test_settings_rejects_invalid_username(self):

        serializer = ChangeUsernameSerializer()

        with self.assertRaises(ValidationError):

            serializer.validate_username(
                "explorer＠example",
            )
