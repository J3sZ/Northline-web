from rest_framework import serializers

from .models import AccountCategory, AccountingConfig, ExchangeRate, FinancialAccount, LedgerEntry


class AccountingConfigSerializer(serializers.ModelSerializer):
    class Meta:
        model = AccountingConfig
        fields = [
            'auto_sync_bcv',
            'iva_rate_percent',
            'bcv_gap_percent',
            'igtf_rate_percent',
            'last_bcv_sync_at',
            'last_bcv_sync_status',
            'updated_at',
        ]
        read_only_fields = ['last_bcv_sync_at', 'last_bcv_sync_status', 'updated_at']


class ExchangeRateSerializer(serializers.ModelSerializer):
    source_label = serializers.CharField(source='get_source_display', read_only=True)

    class Meta:
        model = ExchangeRate
        fields = [
            'id',
            'rate_ves_per_usd',
            'source',
            'source_label',
            'is_active',
            'notes',
            'effective_date',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at']


class FinancialAccountSerializer(serializers.ModelSerializer):
    account_type_label = serializers.CharField(
        source='get_account_type_display', read_only=True
    )

    class Meta:
        model = FinancialAccount
        fields = [
            'id',
            'name',
            'account_type',
            'account_type_label',
            'currency',
            'initial_balance',
            'current_balance',
            'is_active',
            'notes',
            'created_at',
        ]
        read_only_fields = ['id', 'current_balance', 'created_at']

    def create(self, validated_data):
        initial = validated_data.get('initial_balance', 0)
        validated_data['current_balance'] = initial
        return super().create(validated_data)


class AccountCategorySerializer(serializers.ModelSerializer):
    category_type_label = serializers.CharField(
        source='get_category_type_display', read_only=True
    )

    class Meta:
        model = AccountCategory
        fields = [
            'id',
            'code',
            'name',
            'category_type',
            'category_type_label',
            'description',
            'is_active',
        ]


class LedgerEntrySerializer(serializers.ModelSerializer):
    entry_type_label = serializers.CharField(source='get_entry_type_display', read_only=True)
    category_name = serializers.CharField(source='category.name', read_only=True)
    financial_account_name = serializers.CharField(
        source='financial_account.name', read_only=True
    )
    target_account_name = serializers.CharField(
        source='target_account.name', read_only=True, default=''
    )
    partner_name = serializers.CharField(
        source='partner.display_name', read_only=True, default=''
    )
    created_by_name = serializers.CharField(
        source='created_by.display_name', read_only=True, default=''
    )

    class Meta:
        model = LedgerEntry
        fields = [
            'id',
            'entry_number',
            'entry_type',
            'entry_type_label',
            'category',
            'category_name',
            'financial_account',
            'financial_account_name',
            'target_account',
            'target_account_name',
            'currency',
            'amount_original',
            'exchange_rate',
            'amount_usd',
            'source_module',
            'source_id',
            'reference_code',
            'description',
            'partner',
            'partner_name',
            'created_by',
            'created_by_name',
            'occurred_at',
            'created_at',
        ]


class CreateLedgerEntrySerializer(serializers.Serializer):
    entry_type = serializers.ChoiceField(choices=LedgerEntry.EntryType.choices)
    category_id = serializers.IntegerField()
    financial_account_id = serializers.IntegerField()
    target_account_id = serializers.IntegerField(required=False, allow_null=True)
    amount_original = serializers.DecimalField(max_digits=14, decimal_places=2)
    exchange_rate = serializers.DecimalField(
        max_digits=12, decimal_places=4, required=False, allow_null=True
    )
    reference_code = serializers.CharField(max_length=80, required=False, default='')
    description = serializers.CharField(max_length=255)
    partner_id = serializers.IntegerField(required=False, allow_null=True)
    apply_igtf = serializers.BooleanField(required=False, default=False)
