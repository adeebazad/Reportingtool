from dotenv import load_dotenv
import os
import pymysql

load_dotenv()

# Database
DB_HOST = os.getenv("DB_HOST")
DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_NAME = os.getenv("DB_NAME")
DB_PORT = int(os.getenv("DB_PORT", 3306))

# Email
EMAIL_USER = os.getenv("EMAIL_USER")
EMAIL_PASS = os.getenv("EMAIL_PASS")

# Hugging Face / AI
HF_API_TOKEN = os.getenv("HF_API_TOKEN")
HF_MODEL = os.getenv("HF_MODEL")
# Fallback for known incompatible model
# if HF_MODEL == "DianGh/IoTSec-gpt2-model":
#     HF_MODEL = "meta-llama/Llama-3.2-3B-Instruct"
HF_MODEL = "meta-llama/Llama-3.2-3B-Instruct"
# Cache TTL
AI_CACHE_TTL = int(os.getenv("AI_CACHE_TTL", 3600))


def get_db_connection():
    return pymysql.connect(
        host=DB_HOST,
        user=DB_USER,
        password=DB_PASSWORD,
        database=DB_NAME,
        port=DB_PORT,
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=True,
    )
