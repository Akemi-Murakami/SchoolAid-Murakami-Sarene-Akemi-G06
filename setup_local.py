"""Create a local environment file once, without printing or replacing secrets."""
from pathlib import Path
from secrets import token_urlsafe

root = Path(__file__).resolve().parent
template = (root / ".env.example").read_text(encoding="utf-8")
try:
    with (root / ".env").open("x", encoding="utf-8") as output:
        output.write(template.replace("DJANGO_SECRET_KEY=", "DJANGO_SECRET_KEY=" + token_urlsafe(64), 1))
except FileExistsError:
    print("Existing .env left unchanged. Check DJANGO_SECRET_KEY if startup fails.")
else:
    print("Local .env created. Keep it private.")
