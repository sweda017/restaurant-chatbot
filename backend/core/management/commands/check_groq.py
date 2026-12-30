"""Run `python manage.py check_groq` to verify Groq API configuration."""
from django.conf import settings
from django.core.management.base import BaseCommand
from core import groq_client as ai


class Command(BaseCommand):
    help = "Test the Groq API key and configured model."

    def handle(self, *args, **options):
        key = settings.GROQ_API_KEY
        self.stdout.write(f"Model in .env      : {settings.GROQ_MODEL}")
        self.stdout.write(f"API key            : {'(not set)' if not key else key[:6] + '…' + key[-3:]}")
        try:
            client = ai.get_client()
            response = client.chat.completions.create(
                model=settings.GROQ_MODEL,
                messages=[{"role": "user", "content": "Reply with the single word: ready"}],
                max_tokens=10,
            )
            answer = (response.choices[0].message.content or "").strip()
            self.stdout.write(self.style.SUCCESS(f"\nOK: Groq answered using '{settings.GROQ_MODEL}': {answer[:40]}"))
        except Exception as exc:  # noqa: BLE001
            self.stdout.write(self.style.ERROR(f"\nFAIL: {ai.describe_groq_error(exc)}"))
