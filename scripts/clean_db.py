#!/usr/bin/env python
"""
Cleanup script to reset the database.
Useful for testing and development to start fresh.
"""

import sys
import os
from sqlalchemy import text

sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from src.database import engine, Base


def clean_database():
    """Drop all tables and recreate schema"""

    print("🧹 Cleaning database...")

    try:
        # Drop all tables
        Base.metadata.drop_all(bind=engine)
        print("   ✅ All tables dropped")

        # Create tables
        Base.metadata.create_all(bind=engine)
        print("   ✅ Tables recreated")

        print("\n✅ Database cleaned successfully!")
        print("   Run seed_data.py to populate with test data")

    except Exception as e:
        print(f"\n❌ Error cleaning database: {str(e)}")
        raise


if __name__ == "__main__":
    clean_database()