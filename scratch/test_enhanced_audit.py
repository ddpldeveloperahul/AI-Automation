import os, sys, django
sys.path.insert(0, 'AI_Automation')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'AI_Automation.settings')
django.setup()

import ai_app.agent3 as a3

audit = a3.audit_full_website_seo(check_broken_links=False)
print("Health Score:", audit.get("health_score"))
print("Total analyzed:", audit.get("onpage_audit", {}).get("total_posts_analyzed"))
