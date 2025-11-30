import os
from dotenv import load_dotenv

load_dotenv()

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

# OpenAI model for vision analysis
OPENAI_MODEL = "gpt-4o"

# Optional: Restrict bot to specific user IDs (empty list = allow all)
ALLOWED_USER_IDS: list[int] = []  # Add your Telegram user ID here for security
