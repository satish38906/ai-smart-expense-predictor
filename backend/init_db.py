"""Create all tables and default categories:  python backend/init_db.py"""
import os

from config import Config
import db

Config.validate()
schema_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "database", "schema.sql")
with open(schema_path, encoding="utf-8") as fh:
    db.run_script(fh.read())
print("Database initialised from", schema_path)
