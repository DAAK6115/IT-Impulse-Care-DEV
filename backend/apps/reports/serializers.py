from rest_framework import serializers

from .models import Expense


class ExpenseSerializer(serializers.ModelSerializer):
    class Meta:
        model = Expense
        fields = ["id", "campaign", "milestone", "label", "amount", "spent_on", "supplier", "proof_reference",
                  "proof_file", "recorded_by", "created_at"]
        read_only_fields = ["recorded_by", "created_at"]

    def validate(self, a):
        m, c = a.get("milestone"), a.get("campaign", getattr(self.instance, "campaign", None))
        if m and c and m.campaign_id != c.id:
            raise serializers.ValidationError("Le palier n'appartient pas à cette campagne.")
        return a


class MethodBreakdownSerializer(serializers.Serializer):
    payment_method = serializers.CharField()
    label = serializers.CharField()
    amount = serializers.IntegerField()
    count = serializers.IntegerField()


class CampaignReportSerializer(serializers.Serializer):
    campaign_id = serializers.IntegerField()
    campaign = serializers.CharField()
    goal_amount = serializers.IntegerField()
    collected_amount = serializers.IntegerField()
    progress_percent = serializers.FloatField()
    confirmed_count = serializers.IntegerField()
    pending_count = serializers.IntegerField()
    failed_count = serializers.IntegerField()
    contributors_count = serializers.IntegerField()
    material_donations_count = serializers.IntegerField()
    expenses_amount = serializers.IntegerField()
    balance = serializers.IntegerField()
    by_method = MethodBreakdownSerializer(many=True)
    milestones_unlocked = serializers.IntegerField()
    milestones_total = serializers.IntegerField()


class GlobalReportSerializer(serializers.Serializer):
    generated_at = serializers.DateTimeField()
    totals = CampaignReportSerializer()
    campaigns = CampaignReportSerializer(many=True)
