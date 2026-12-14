"""Creates backend/.env from .env.example with a random JWT secret. An existing .env only gets new blank settings at the end."""
import secrets
from pathlib import Path

folder = Path(__file__).resolve().parent / "backend"
target = folder / ".env"
if not target.exists():
    lines = (folder / ".env.example").read_text(encoding="utf-8").splitlines()[2:]
    text = "\n".join(["# Your private settings. Never share or commit this file.", *lines]) + "\n"
    target.write_text(text.replace("JWT_SECRET=", "JWT_SECRET=" + secrets.token_hex(32)), encoding="utf-8")
    print("Created backend/.env. Open it to add your Gemini key.")
else:
    have = target.read_text(encoding="utf-8-sig", errors="replace")
    blocks = (folder / ".env.example").read_text(encoding="utf-8").strip().split("\n\n")
    for name in ("GMAIL_ADDRESS", "ADMIN_EMAIL"):  # settings that came after the first version
        if name not in have:
            block = next(b for b in blocks if f"\n{name}=" in b)
            with target.open("a", encoding="utf-8") as file:  # only adds lines at the end
                file.write(f"\n\n{block}\n")
            print(f"Added a blank {name} to backend/.env.")
