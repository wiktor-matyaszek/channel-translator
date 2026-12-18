"""Regression coverage for localized text passed to the dubbing model."""

import unittest

from spoken_numbers import speakable


class SpeakableTests(unittest.TestCase):
    def test_english_thousands_and_decimal(self):
        self.assertEqual(
            speakable("2,547 views and 1.7 hours.", "en"),
            "Two thousand five hundred and forty-seven views and one point seven hours.",
        )

    def test_german_thousands_and_decimal(self):
        self.assertEqual(
            speakable("2.547 Aufrufe und 1,7 Stunden.", "de"),
            "Zweitausendfünfhundertsiebenundvierzig Aufrufe und eins Komma sieben Stunden.",
        )

    def test_percent(self):
        self.assertEqual(
            speakable("25% of the audience.", "en"),
            "Twenty-five percent of the audience.",
        )

    def test_german_day_and_month(self):
        self.assertEqual(speakable("26. Oktober", "de"), "Sechsundzwanzigsten Oktober")

    def test_russian_million_abbreviation(self):
        self.assertEqual(speakable("2 млн просмотров", "ru"), "Два миллиона просмотров")
