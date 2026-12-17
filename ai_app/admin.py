from django.contrib import admin
from django.apps import apps
from ai_app.models import (
    WpUsers, WpPosts, WpWcOrders, WpComments,
    Lead, ActivityLog, Approval, Escalation,
    MarketingGoalAndBudget, HourlyAnalytic, AutomationRule,
    AgentTask, AgentExecutionLog, AgentContent, SocialMediaDraft, CustomerReplySuggestion
)


# ==============================================================================
# WordPress Models Admin
# ==============================================================================

@admin.register(WpUsers)
class WpUsersAdmin(admin.ModelAdmin):
    list_display = ('id', 'user_login', 'user_email', 'display_name', 'user_registered')
    search_fields = ('user_login', 'user_email', 'display_name')
    ordering = ('-id',)


@admin.register(WpPosts)
class WpPostsAdmin(admin.ModelAdmin):
    list_display = ('id', 'post_title', 'post_type', 'post_status', 'post_date')
    list_filter = ('post_type', 'post_status')
    search_fields = ('post_title', 'post_content')
    ordering = ('-post_date',)


@admin.register(WpWcOrders)
class WpWcOrdersAdmin(admin.ModelAdmin):
    list_display = ('id', 'status', 'total_amount', 'currency', 'billing_email', 'date_created_gmt')
    list_filter = ('status', 'currency')
    search_fields = ('id', 'billing_email', 'transaction_id')
    ordering = ('-date_created_gmt',)


@admin.register(WpComments)
class WpCommentsAdmin(admin.ModelAdmin):
    list_display = ('comment_id', 'comment_author', 'comment_author_email', 'comment_date', 'comment_approved')
    list_filter = ('comment_approved',)
    search_fields = ('comment_author', 'comment_author_email', 'comment_content')


# ==============================================================================
# Dashboard Models Admin
# ==============================================================================

@admin.register(Lead)
class LeadAdmin(admin.ModelAdmin):
    list_display = ('name', 'source', 'score', 'score_category', 'stage', 'deal_value', 'is_called', 'created_at')
    list_filter = ('stage', 'score_category', 'source', 'is_called')
    search_fields = ('name', 'email', 'phone', 'message')
    ordering = ('-created_at',)


@admin.register(ActivityLog)
class ActivityLogAdmin(admin.ModelAdmin):
    list_display = ('agent', 'category', 'what', 'created_at')
    list_filter = ('category', 'agent')
    search_fields = ('what', 'why')
    ordering = ('-created_at',)


@admin.register(Approval)
class ApprovalAdmin(admin.ModelAdmin):
    list_display = ('item_type', 'title', 'channel', 'status', 'budget_amount', 'created_at')
    list_filter = ('status', 'item_type', 'channel')
    search_fields = ('title', 'content_body')
    ordering = ('-created_at',)


@admin.register(Escalation)
class EscalationAdmin(admin.ModelAdmin):
    list_display = ('sender', 'channel', 'reason', 'is_resolved', 'created_at')
    list_filter = ('is_resolved', 'channel', 'reason')
    search_fields = ('sender', 'message')
    ordering = ('-created_at',)


@admin.register(MarketingGoalAndBudget)
class MarketingGoalAndBudgetAdmin(admin.ModelAdmin):
    list_display = ('month_year', 'monthly_ad_budget', 'ad_spend_so_far', 'daily_budget', 'target_leads')


@admin.register(HourlyAnalytic)
class HourlyAnalyticAdmin(admin.ModelAdmin):
    list_display = ('date', 'hour', 'sessions', 'leads')
    list_filter = ('date',)
    ordering = ('-date', '-hour')


@admin.register(AutomationRule)
class AutomationRuleAdmin(admin.ModelAdmin):
    list_display = ('rule_key', 'done_by', 'fired_count', 'is_enabled')
    list_filter = ('is_enabled', 'done_by')
    search_fields = ('rule_key', 'when_trigger', 'then_action')


# ==============================================================================
# Multi-Agent Models Admin
# ==============================================================================

@admin.register(AgentTask)
class AgentTaskAdmin(admin.ModelAdmin):
    list_display = ('id', 'agent_name', 'task_type', 'title', 'status', 'priority', 'requires_human', 'created_at')
    list_filter = ('agent_name', 'task_type', 'status', 'priority', 'requires_human')
    search_fields = ('title', 'description', 'error_message')
    ordering = ('-created_at',)


@admin.register(AgentExecutionLog)
class AgentExecutionLogAdmin(admin.ModelAdmin):
    list_display = ('id', 'agent_name', 'action', 'level', 'created_at')
    list_filter = ('level', 'agent_name')
    search_fields = ('action', 'message')
    ordering = ('-created_at',)


@admin.register(AgentContent)
class AgentContentAdmin(admin.ModelAdmin):
    list_display = ('id', 'blog_draft_title', 'topic', 'status', 'wp_post_id', 'created_at')
    list_filter = ('status',)
    search_fields = ('blog_draft_title', 'topic', 'revised_title')
    ordering = ('-created_at',)


@admin.register(SocialMediaDraft)
class SocialMediaDraftAdmin(admin.ModelAdmin):
    list_display = ('id', 'platform', 'status', 'created_at')
    list_filter = ('platform', 'status')
    search_fields = ('post_text',)
    ordering = ('-created_at',)


@admin.register(CustomerReplySuggestion)
class CustomerReplySuggestionAdmin(admin.ModelAdmin):
    list_display = ('id', 'intent', 'lead_priority', 'needs_human_escalation', 'send_status', 'created_at')
    list_filter = ('lead_priority', 'needs_human_escalation', 'send_status')
    search_fields = ('customer_message', 'suggested_reply', 'intent')
    ordering = ('-created_at',)


# Register all remaining WordPress models dynamically
app_models = apps.get_app_config('ai_app').get_models()
for model in app_models:
    try:
        admin.site.register(model)
    except Exception:
        pass
