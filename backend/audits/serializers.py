from rest_framework import serializers
from scanners.core import ScanError
from scanners.engine import TOOLS
from scanners.network import domain_name, selector_name
from .models import Audit


class StartSerializer(serializers.Serializer):
    domain = serializers.CharField(max_length=253)
    tool = serializers.ChoiceField(choices=list(TOOLS), default='all')
    selector = serializers.CharField(max_length=100, default='', allow_blank=True)

    def validate_domain(self, value):
        try:
            return domain_name(value)
        except ScanError as exc:
            raise serializers.ValidationError(str(exc)) from None

    def validate_selector(self, value):
        try:
            return selector_name(value)
        except ScanError as exc:
            raise serializers.ValidationError(str(exc)) from None


class AuditSerializer(serializers.ModelSerializer):
    def to_representation(self, instance):
        from reports.localization import language_code, localize_finding
        data = super().to_representation(instance)
        language = language_code(self.context.get('language', 'es'))
        data['findings'] = [localize_finding(finding, language) for finding in data['findings']]
        data['language'] = language
        return data

    class Meta:
        model = Audit
        fields = ['id', 'domain', 'selector', 'tool', 'state', 'progress', 'findings',
                  'score', 'error', 'cached', 'created_at', 'finished_at']
