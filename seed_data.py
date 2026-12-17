import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'AI_Automation.settings')
django.setup()

from ai_app.models import (
    Lead, ActivityLog, Approval, Escalation,
    MarketingGoalAndBudget, HourlyAnalytic, AutomationRule
)

# 1. Marketing Goal and Budget
if not MarketingGoalAndBudget.objects.exists():
    MarketingGoalAndBudget.objects.create(
        month_year='2026-11',
        monthly_ad_budget=45000.00,
        ad_spend_so_far=31800.00,
        daily_budget=1500.00,
        target_leads=120,
        target_bookings=25,
        target_sessions=9000,
        target_published_content=30,
        latest_recommendation_title='Push "seo services dehradun" into top 3',
        latest_recommendation_desc='You rank #6 with 590 searches a month. Refresh the page and add FAQs.'
    )
    print('Created MarketingGoalAndBudget')

# 2. Automation Rules
if not AutomationRule.objects.exists():
    rules_data = [
        ('enquiry', 'A new enquiry arrives (form, chat, WhatsApp, Facebook/Instagram, phone, ads)', 'De-duplicate -> AI score 0-100 -> tag hot/warm/cold -> add to CRM pipeline as New', 'Lead capture & CRM', 'Scoring threshold in Settings'),
        ('hot', 'Lead score >= 70', 'Send you a high-value lead alert instantly', 'CRM', 'Alert on/off, threshold'),
        ('instant', 'Lead added to CRM', 'Instant AI email + WhatsApp reply within seconds -> stage moves to Contacted', 'Follow-up engine', 'Sequence on/off, edit steps'),
        ('nurture', '2 / 4 / 7 days after enquiry with no booking', 'AI nurture email -> WhatsApp check-in -> re-engagement message', 'Follow-up engine', 'Edit delays & channels'),
        ('booking', 'Lead asks to book (chat/WhatsApp) or is qualified', 'Book next free consultation slot -> confirmation email + WhatsApp -> stage Qualified', 'AI Customer Assistant', 'Business hours'),
        ('won', 'Deal marked Won', 'Stop nurture -> review request after 3 days', 'Follow-up engine', 'Sequence on/off'),
        ('inactive', 'No contact for 14 days on an open lead', 'Re-engagement email + WhatsApp', 'Follow-up engine', 'Days in Settings'),
        ('cycle', 'Every hour (or Run AI cycle)', 'Orchestrator reads goals -> plans -> assigns tasks to all 6 agents -> publishes -> analyses', 'AI Marketing Manager', 'Interval, priorities'),
        ('draft', 'An agent drafts content (blog, post, email, SEO fix)', 'Goes to your approval queue - or straight to schedule if auto-approve is on', 'Content / Social / SEO agents', 'Approve content on/off'),
        ('publish', 'Approved content reaches its scheduled time', 'Publish to WordPress, Google Business, Facebook, Instagram, LinkedIn, YouTube, email', 'Publish & distribute', 'Connected channels'),
        ('variant', 'An ad variant CTR is < 60% of campaign average', 'Pause it and launch an AI-written challenger', 'AI Ads Agent', 'Auto-optimise per campaign'),
        ('pacing', 'Month projected to go over budget', 'Cut daily budgets so spend lands exactly on the limit', 'AI Ads Agent', 'Monthly budgets'),
        ('scale', 'Campaign under-pacing with best cost per lead', 'Request a budget increase - waits for your approval', 'AI Ads Agent', 'Budget approvals on/off'),
        ('comment', 'Someone comments on a post', 'AI replies; complaints / refunds are escalated to you', 'AI Social Media Agent', 'Auto-reply on/off'),
        ('research', 'Each AI cycle', 'Re-score keyword opportunities, mine enquiry language, check competitors & rankings', 'AI Research + SEO agents', 'Keywords & competitors'),
        ('report', 'Every week / month', 'Generate report with AI summary + recommendations', 'Reporting & AI analysis', 'Notifications'),
    ]
    for r in rules_data:
        AutomationRule.objects.create(
            rule_key=r[0], when_trigger=r[1], then_action=r[2], done_by=r[3], user_control=r[4], fired_count=0
        )
    print('Created AutomationRules')

# 3. Sample Leads
if not Lead.objects.exists():
    sample_leads = [
        ('Rohit Rawat', 'website_form', 'rohit.rawat@gmail.com', '+91 98970 12345', 'Need a quote for an e-commerce website, budget around 80k.', 82, 'hot', ['pricing-intent', 'budget-stated', 'urgent'], ['website_form enquiry +20', 'asks price +15', 'phone +12'], 'new', 65000.00, True),
        ('Priya Sharma', 'google_ads', 'priya@gmail.com', '+91 98765 43210', 'Looking for SEO services for my local clinic in Dehradun.', 74, 'hot', ['in-service-area', 'wants-call'], ['google_ads +18', 'phone +12', 'local +8'], 'contacted', 45000.00, True),
        ('Amit Negi', 'whatsapp', 'amit.negi@outlook.com', '+91 94120 54321', 'Interested in CRM software development packages.', 62, 'warm', ['pricing-intent'], ['whatsapp +16', 'email +8'], 'qualified', 80000.00, False),
        ('Sneha Bisht', 'live_chat', 'sneha@bisht.in', '+91 98370 11223', 'Can we book a consultation call for website redesign?', 68, 'warm', ['wants-call'], ['live_chat +18', 'wants call +10'], 'proposal', 55000.00, False),
        ('Vikram Gupta', 'phone', 'vikram.gupta@gmail.com', '+91 97600 99887', 'Confirmed website design contract, starting work.', 90, 'hot', ['won'], ['deal won'], 'won', 95000.00, False),
        ('Meera Joshi', 'meta_ads', 'meera@gmail.com', '+91 98971 22334', 'Just exploring options for mobile apps.', 38, 'cold', ['exploring'], ['meta_ads +14'], 'lost', 40000.00, False),
    ]
    for name, src, email, ph, msg, sc, cat, tags, reasons, stg, val, hot in sample_leads:
        Lead.objects.create(
            name=name, source=src, email=email, phone=ph, message=msg,
            score=sc, score_category=cat, tags=tags, score_reasons=reasons,
            stage=stg, deal_value=val, is_hot_alert=hot
        )
    print('Created Sample Leads')

# 4. Approvals
if not Approval.objects.exists():
    Approval.objects.create(
        item_type='Blog article',
        title='The Complete Guide to E-Commerce Website Development in 2026',
        agent='content',
        channel='Website',
        status='pending'
    )
    Approval.objects.create(
        item_type='Budget increase',
        title='Add ₹200/day to "Search - Website Design" (cheapest leads)',
        agent='ads',
        channel='Google Ads',
        budget_amount=200.00,
        status='pending'
    )
    print('Created Sample Approvals')

# 5. Escalation
if not Escalation.objects.exists():
    Escalation.objects.create(
        sender='@karan_singh99',
        channel='Instagram',
        message='Still waiting for my invoice and call back from support!',
        reason='complaint',
        is_resolved=False
    )
    print('Created Sample Escalation')

# 6. Activity Logs
if not ActivityLog.objects.exists():
    ActivityLog.objects.create(
        agent='orch',
        category='ai',
        what='AI Manager planned this hour: 9 jobs for 6 agents',
        why='all goals are on track, keeping standard hourly optimization plan',
        workflow_path=['Your goals', 'AI Manager', '6 agents'],
        chips=[['plan', 'blue']]
    )
    ActivityLog.objects.create(
        agent='crm',
        category='lead',
        what='New enquiry from Rohit Rawat via Website form - scored 82 (hot)',
        why='scored on asks price +15, phone +12, email +8',
        workflow_path=['Website form', 'Lead capture', 'AI scoring', 'CRM'],
        chips=[['hot', 'red'], ['call today', 'red']]
    )
    print('Created ActivityLogs')

print('All Seed Data Finished Successfully!')

