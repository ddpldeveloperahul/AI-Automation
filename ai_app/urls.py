from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView
from ai_app import views
from ai_app import auth_views

urlpatterns = [
    # Authentication & JWT Token Endpoints
    path("api/auth/signup/", auth_views.signup_api, name="api_auth_signup"),
    path("api/auth/register/", auth_views.signup_api, name="api_auth_register"),
    path("api/auth/login/", auth_views.login_api, name="api_auth_login"),
    path("api/auth/logout/", auth_views.logout_api, name="api_auth_logout"),
    path("api/auth/token/refresh/", TokenRefreshView.as_view(), name="api_auth_token_refresh"),
    path("api/auth/me/", auth_views.current_user_api, name="api_auth_me"),
    path("api/auth/forgot-password/", auth_views.forgot_password_api, name="api_auth_forgot_password"),
    path("api/auth/reset-password/", auth_views.reset_password_api, name="api_auth_reset_password"),
    path("api/auth/change-password/", auth_views.change_password_api, name="api_auth_change_password"),

    # Authentication Web UI Pages
    path("auth/login/", auth_views.login_page, name="auth_login_page"),
    path("auth/signup/", auth_views.signup_page, name="auth_signup_page"),
    path("auth/forgot-password/", auth_views.forgot_password_page, name="auth_forgot_password_page"),
    path("auth/reset-password/", auth_views.reset_password_page, name="auth_reset_password_page"),

    # Dashboard Template Views
    path("", views.list_posts, name="dashboard"),
    path("list/", views.list_posts, name="list"),

    # Core Dashboard REST APIs
    path("api/dashboard/stats/", views.dashboard_stats_api, name="api_dashboard_stats"),
    path("api/leads/", views.leads_list_api, name="api_leads_list"),
    path("api/leads/<int:pk>/", views.lead_detail_api, name="api_lead_detail"),
    path("api/leads/enquiry/", views.lead_enquiry_create_api, name="api_lead_enquiry_create"),
    path("api/leads/<int:pk>/stage/", views.lead_update_stage_api, name="api_lead_update_stage"),
    path("api/attention/", views.attention_api, name="api_attention"),
    path("api/approvals/", views.approvals_list_api, name="api_approvals_list"),
    path("api/approvals/<int:pk>/", views.approval_detail_api, name="api_approval_detail"),
    path("api/approvals/<int:pk>/action/", views.approval_action_api, name="api_approval_action"),
    path("api/approvals/approve-all/", views.approve_all_content_api, name="api_approve_all"),
    path("api/escalations/<int:pk>/resolve/", views.escalation_resolve_api, name="api_escalation_resolve"),
    path("api/activity-feed/", views.activity_feed_api, name="api_activity_feed"),
    path("api/goals-budget/", views.goals_budget_api, name="api_goals_budget"),
    path("api/analytics/hourly/", views.hourly_analytics_api, name="api_hourly_analytics"),
    path("api/rules/", views.rules_api, name="api_rules"),

    # Multi-Agent Workflow Execution Endpoints (Agents 1, 2, 3, 4 & Orchestrator)
    path("api/agents/run-cycle/", views.trigger_agent_cycle_api, name="api_agent_run_cycle"),
    path("api/agents/agent<int:agent_num>/run/", views.trigger_single_agent_api, name="api_agent_single_run"),
    path("api/agents/tasks/", views.agent_tasks_list_api, name="api_agent_tasks_list"),
    path("api/agents/tasks/<int:pk>/", views.agent_task_detail_api, name="api_agent_task_detail"),
    path("api/agents/logs/", views.agent_execution_logs_api, name="api_agent_logs"),
    path("api/agents/content/", views.agent_content_list_api, name="api_agent_content_list"),
    path("api/agents/content/<int:pk>/", views.agent_content_detail_api, name="api_agent_content_detail"),
    path("api/agents/content/<int:pk>/action/", views.agent_content_action_api, name="api_agent_content_action"),
    path("api/agents/social-drafts/", views.agent_social_drafts_api, name="api_agent_social_drafts_list"),
    path("api/agents/social-drafts/<int:pk>/", views.agent_social_drafts_api, name="api_agent_social_drafts_detail"),
    path("api/agents/customer-replies/", views.agent_customer_replies_api, name="api_agent_customer_replies_list"),
    path("api/agents/customer-replies/<int:pk>/", views.agent_customer_replies_api, name="api_agent_customer_replies_detail"),
    path("api/agents/ad-proposals/", views.agent_ad_proposals_api, name="api_agent_ad_proposals_list"),
    path("api/agents/ad-proposals/<int:pk>/action/", views.agent_ad_proposals_api, name="api_agent_ad_proposals_action"),
    path("api/agents/customer-enquiries/process/", views.customer_enquiries_process_api, name="api_customer_enquiries_process"),
    path("api/agents/background-status/", views.background_worker_status_api, name="api_background_status"),
    path("api/agents/integrations/status/", views.agent_integrations_status_api, name="api_integrations_status"),

    # Dedicated WordPress REST API Endpoints
    path("api/wordpress/status/", views.wordpress_status_api, name="api_wordpress_status"),
    path("api/wordpress/test-connection/", views.wordpress_test_connection_api, name="api_wordpress_test_connection"),
    path("api/wordpress/categories/", views.wordpress_categories_api, name="api_wordpress_categories"),
    path("api/wordpress/tags/", views.wordpress_tags_api, name="api_wordpress_tags"),
    path("api/wordpress/posts/", views.wordpress_posts_api, name="api_wordpress_posts"),

    # Agent 3 360-degree Site SEO Audit & Auto-Fix Endpoints
    path("api/seo/site-audit/", views.seo_site_audit_api, name="api_seo_site_audit"),
    path("api/seo/auto-fix/", views.seo_auto_fix_api, name="api_seo_auto_fix"),
    path("api/seo/competitor-research/", views.seo_competitor_research_api, name="api_seo_competitor_research"),
    path("api/seo/keyword-research/", views.seo_keyword_research_api, name="api_seo_keyword_research"),
    path("api/seo/blueprint/", views.seo_blueprint_latest_api, name="api_seo_blueprint_latest"),
    path("api/seo/tasks/", views.seo_tasks_list_api, name="api_seo_tasks_list"),
    path("api/seo/tasks/<int:pk>/rollback/", views.seo_task_rollback_api, name="api_seo_task_rollback"),
    path("api/seo/audits/", views.seo_audits_list_api, name="api_seo_audits_list"),
    path("api/seo/audits/<str:filename>/download/", views.seo_audit_download_api, name="api_seo_audit_download"),
    path("api/seo/audits/<str:filename>/view/", views.seo_audit_view_api, name="api_seo_audit_view"),
    path("api/seo/audits/<str:filename>/delete/", views.seo_audit_delete_api, name="api_seo_audit_delete"),

    # Post-Publishing SEO Monitoring Endpoints (Features A, B & C)
    path("api/seo/monitoring/run-all/", views.seo_monitoring_run_all_api, name="api_seo_monitoring_run_all"),
    path("api/seo/monitoring/indexing/24h/", views.seo_monitoring_indexing_24h_api, name="api_seo_monitoring_24h"),
    path("api/seo/monitoring/indexing/48h/", views.seo_monitoring_indexing_48h_api, name="api_seo_monitoring_48h"),
    path("api/seo/monitoring/performance/7d/", views.seo_monitoring_performance_7d_api, name="api_seo_monitoring_7d"),
    path("api/seo/monitoring/report/30d/", views.seo_monitoring_report_30d_api, name="api_seo_monitoring_30d"),
    path("api/seo/monitoring/history/", views.seo_monitoring_history_api, name="api_seo_monitoring_history"),
    path("api/seo/monitoring/mode/", views.seo_monitoring_mode_api, name="api_seo_monitoring_mode"),

    # Website Speed & Media Optimization Endpoints
    path("api/seo/speed/audit/", views.seo_speed_audit_api, name="api_seo_speed_audit"),
    path("api/seo/speed/optimize-media/", views.seo_speed_optimize_media_api, name="api_seo_speed_optimize_media"),
    path("api/seo/speed/optimize-html/", views.seo_speed_optimize_html_api, name="api_seo_speed_optimize_html"),

    # Spelling & Typo Audit / Auto-Fix Endpoints
    path("api/seo/spelling/audit/", views.seo_spelling_audit_api, name="api_seo_spelling_audit"),
    path("api/seo/spelling/fix/", views.seo_spelling_fix_api, name="api_seo_spelling_fix"),

    # One-Click Full Website SEO Pipeline
    path("api/seo/run-full-website-seo/", views.seo_run_full_website_seo_api, name="api_seo_run_full_website_seo"),
]
