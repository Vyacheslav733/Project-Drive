import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    BOT_TOKEN = os.getenv('BOT_TOKEN')
    ADMIN_ID = os.getenv('ADMIN_ID')
    DATA_DIR = "data/"
    STUDENT_ORGANIZATIONS = "student_organizations.json"
    INTERESTS_FILE = "interests.json"
    PROFILES_FILE = "user_profiles.json"
