"""python manage.py check_gemini  -> tells you exactly why the chatbot can or cannot reach Gemini."""
from django.conf import settings
from django.core.management.base import BaseCommand

from core import gemini_client as gc


class Command(BaseCommand):
    help = "Test the Gemini API key and model, and list the models your key can use."

    def handle(self, *args, **options):
        out = self.stdout.write
        key = settings.GEMINI_API_KEY
        out(f"Model in .env      : {settings.GEMINI_MODEL}")
        out(f"Fallback models    : {', '.join(settings.GEMINI_FALLBACK_MODELS) or '-'}")
        out(f"API key            : {'(not set)' if not key else key[:6] + '…' + key[-3:]}")
        try:
            client = gc.get_client()
        except gc.GeminiUnavailable as exc:
            return out(self.style.ERROR(f"\nFAIL: {gc.describe_gemini_error(exc)}"))

        names = []
        try:
            for m in client.models.list():
                actions = getattr(m, "supported_actions", None) or []
                if not actions or "generateContent" in actions:
                    names.append(m.name.replace("models/", ""))
            flash = [n for n in names if "flash" in n]
            out(f"\nModels available to your key ({len(names)}). Flash models: {', '.join(flash[:12]) or 'none'}")
        except Exception as exc:  # noqa: BLE001
            return out(self.style.ERROR(f"\nFAIL listing models: {gc.describe_gemini_error(exc)}"))

        try:
            resp = gc._generate(client, "Reply with the single word: ready", None)
            out(self.style.SUCCESS(f"\nOK: Gemini answered using '{gc._working_model}': {resp.text.strip()[:40]}"))
            if gc._working_model != settings.GEMINI_MODEL:
                out(f"Tip: set GEMINI_MODEL={gc._working_model} in backend/.env")
        except Exception as exc:  # noqa: BLE001
            out(self.style.ERROR(f"\nFAIL: {gc.describe_gemini_error(exc)}"))
            if flash:
                out(f"Try setting GEMINI_MODEL={flash[0]} in backend/.env")
