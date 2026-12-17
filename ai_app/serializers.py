from rest_framework import serializers
from ai_app.models import (
    Lead, ActivityLog, Approval, Escalation,
    MarketingGoalAndBudget, HourlyAnalytic, AutomationRule,
    AgentTask, AgentExecutionLog, AgentContent, SocialMediaDraft, CustomerReplySuggestion,
    PostPublishMonitorRecord, SeoMonitoringRunRecord
)


class LeadSerializer(serializers.ModelSerializer):
    class Meta:
        model = Lead
        fields = '__all__'


class ActivityLogSerializer(serializers.ModelSerializer):
    created_at_formatted = serializers.SerializerMethodField()

    class Meta:
        model = ActivityLog
        fields = '__all__'

    def get_created_at_formatted(self, obj):
        return obj.created_at.strftime("%d %b · %H:%M IST")


class ApprovalSerializer(serializers.ModelSerializer):
    created_at_formatted = serializers.SerializerMethodField()

    class Meta:
        model = Approval
        fields = '__all__'

    def get_created_at_formatted(self, obj):
        return obj.created_at.strftime("%d %b · %H:%M IST")


class EscalationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Escalation
        fields = '__all__'


class MarketingGoalAndBudgetSerializer(serializers.ModelSerializer):
    class Meta:
        model = MarketingGoalAndBudget
        fields = '__all__'


class HourlyAnalyticSerializer(serializers.ModelSerializer):
    class Meta:
        model = HourlyAnalytic
        fields = '__all__'


class AutomationRuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = AutomationRule
        fields = '__all__'


class AgentExecutionLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AgentExecutionLog
        fields = '__all__'


class AgentTaskSerializer(serializers.ModelSerializer):
    execution_logs = AgentExecutionLogSerializer(many=True, read_only=True)

    class Meta:
        model = AgentTask
        fields = '__all__'


class AgentContentSerializer(serializers.ModelSerializer):
    class Meta:
        model = AgentContent
        fields = '__all__'


class SocialMediaDraftSerializer(serializers.ModelSerializer):
    class Meta:
        model = SocialMediaDraft
        fields = '__all__'


class CustomerReplySuggestionSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomerReplySuggestion
        fields = '__all__'


class PostPublishMonitorRecordSerializer(serializers.ModelSerializer):
    class Meta:
        model = PostPublishMonitorRecord
        fields = '__all__'


class SeoMonitoringRunRecordSerializer(serializers.ModelSerializer):
    class Meta:
        model = SeoMonitoringRunRecord
        fields = '__all__'
