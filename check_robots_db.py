import os, sys
import django

# Setup Django
sys.path.insert(0, os.path.abspath('AI_Automation'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'AI_Automation.settings')
django.setup()

from django.db import connection

with connection.cursor() as cursor:
    cursor.execute("SELECT option_name, option_value FROM wp_options WHERE option_value LIKE '%Googlebot%' OR option_value LIKE '%Disallow%' OR option_name LIKE '%robot%'")
    rows = cursor.fetchall()
    print(f"Found {len(rows)} matching options:")
    for r in rows:
        print(f"Option: {r[0]}")
        print(f"Value: {r[1][:200]}")
        print("-" * 40)
