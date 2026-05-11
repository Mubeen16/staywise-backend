from django.contrib import admin
from django.utils.html import format_html
from .models import (
    Hotel, RoomType, Booking, Prediction, ModelPerformance,
    DriftAlert, ABTest, ABTestAssignment, Feature
)


# ============================================================================
# HOTEL ADMIN
# ============================================================================

@admin.register(Hotel)
class HotelAdmin(admin.ModelAdmin):
    list_display = ['name', 'location', 'manager', 'total_rooms', 'cost_per_room', 'is_active', 'created_at']
    list_filter = ['is_active', 'created_at', 'manager']
    search_fields = ['name', 'location']
    readonly_fields = ['created_at', 'updated_at']
    
    fieldsets = (
        ('Basic Info', {
            'fields': ('name', 'location', 'manager')
        }),
        ('Configuration', {
            'fields': ('total_rooms', 'cost_per_room', 'is_active')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )


# ============================================================================
# ROOM TYPE ADMIN
# ============================================================================

@admin.register(RoomType)
class RoomTypeAdmin(admin.ModelAdmin):
    list_display = ['name', 'hotel', 'count', 'base_price', 'created_at']
    list_filter = ['hotel', 'created_at']
    search_fields = ['name', 'hotel__name']
    readonly_fields = ['created_at']


# ============================================================================
# BOOKING ADMIN
# ============================================================================

@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = [
        'guest_name', 'hotel', 'room_type', 'check_in_date',
        'nights', 'price_paid', 'status_badge', 'created_at'
    ]
    list_filter = ['hotel', 'status', 'guest_type', 'check_in_date', 'is_cancelled']
    search_fields = ['guest_name', 'guest_email', 'hotel__name']
    readonly_fields = ['booking_date', 'created_at', 'updated_at', 'nights']
    date_hierarchy = 'check_in_date'
    
    fieldsets = (
        ('Booking Info', {
            'fields': ('hotel', 'room_type', 'booking_date')
        }),
        ('Dates', {
            'fields': ('check_in_date', 'check_out_date', 'nights')
        }),
        ('Guest Info', {
            'fields': ('guest_name', 'guest_email', 'guest_phone', 'is_repeat_guest')
        }),
        ('Booking Details', {
            'fields': ('occupancy_rate', 'days_in_advance', 'guest_type', 'price_paid')
        }),
        ('Status', {
            'fields': ('status', 'is_cancelled', 'cancellation_date')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def status_badge(self, obj):
        colors = {
            'confirmed': 'green',
            'cancelled': 'red',
            'no_show': 'orange',
            'completed': 'blue'
        }
        color = colors.get(obj.status, 'gray')
        return format_html(
            '<span style="color: {}; font-weight: bold;">{}</span>',
            color,
            obj.get_status_display()
        )
    status_badge.short_description = 'Status'


# ============================================================================
# PREDICTION ADMIN
# ============================================================================

@admin.register(Prediction)
class PredictionAdmin(admin.ModelAdmin):
    list_display = [
        'booking', 'predicted_revenue', 'recommended_price',
        'prediction_confidence', 'model_version', 'created_at'
    ]
    list_filter = ['model_version', 'created_at']
    readonly_fields = ['created_at', 'updated_at']
    search_fields = ['booking__guest_name', 'booking__hotel__name']
    date_hierarchy = 'created_at'
    
    fieldsets = (
        ('Booking', {
            'fields': ('booking',)
        }),
        ('Predictions', {
            'fields': (
                'predicted_revenue', 'predicted_cancellation_probability',
                'predicted_occupancy_forecast'
            )
        }),
        ('Recommendations', {
            'fields': (
                'recommended_price', 'expected_revenue', 'price_uplift'
            )
        }),
        ('Model Info', {
            'fields': ('model_version', 'prediction_confidence')
        }),
        ('Explainability', {
            'fields': ('top_features', 'feature_importance'),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def has_add_permission(self, request):
        """Predictions auto-created, don't allow manual creation"""
        return False
    
    def has_delete_permission(self, request, obj=None):
        """Keep all predictions for audit"""
        return False


# ============================================================================
# MODEL PERFORMANCE ADMIN
# ============================================================================

@admin.register(ModelPerformance)
class ModelPerformanceAdmin(admin.ModelAdmin):
    list_display = [
        'hotel', 'metric_date', 'r2_score_badge', 'mae_revenue',
        'cancellation_f1', 'data_drift_score', 'model_version'
    ]
    list_filter = ['hotel', 'metric_date', 'model_version']
    readonly_fields = ['metric_date', 'created_at']
    date_hierarchy = 'metric_date'
    
    fieldsets = (
        ('Identification', {
            'fields': ('hotel', 'metric_date', 'model_version')
        }),
        ('Revenue Metrics', {
            'fields': ('mae_revenue', 'rmse_revenue', 'r2_score', 'mape_revenue')
        }),
        ('Cancellation Metrics', {
            'fields': (
                'cancellation_precision', 'cancellation_recall',
                'cancellation_f1', 'cancellation_auc'
            )
        }),
        ('Forecasting', {
            'fields': ('forecast_mape',)
        }),
        ('Data Quality', {
            'fields': (
                'predictions_made', 'data_drift_score',
                'concept_drift_detected'
            )
        }),
        ('Timestamps', {
            'fields': ('created_at',),
            'classes': ('collapse',)
        }),
    )
    
    def r2_score_badge(self, obj):
        if obj.r2_score >= 0.85:
            color = 'green'
        elif obj.r2_score >= 0.70:
            color = 'orange'
        else:
            color = 'red'
        
        return format_html(
            '<span style="color: {}; font-weight: bold;">{:.3f}</span>',
            color,
            obj.r2_score
        )
    r2_score_badge.short_description = 'R² Score'
    
    def has_add_permission(self, request):
        """Auto-calculated daily"""
        return False


# ============================================================================
# DRIFT ALERT ADMIN
# ============================================================================

@admin.register(DriftAlert)
class DriftAlertAdmin(admin.ModelAdmin):
    list_display = [
        'hotel', 'alert_type', 'severity_badge', 'is_resolved',
        'drift_score', 'created_at'
    ]
    list_filter = ['alert_type', 'severity', 'is_resolved', 'created_at']
    readonly_fields = ['created_at', 'updated_at']
    search_fields = ['hotel__name', 'message']
    date_hierarchy = 'created_at'
    
    fieldsets = (
        ('Alert Info', {
            'fields': ('hotel', 'alert_type', 'severity', 'message')
        }),
        ('Details', {
            'fields': ('drift_score', 'affected_metric')
        }),
        ('Resolution', {
            'fields': ('is_resolved', 'resolved_at', 'resolution_notes')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    actions = ['mark_resolved']
    
    def severity_badge(self, obj):
        colors = {
            1: 'blue',      # Low
            2: 'orange',    # Medium
            3: 'red'        # High
        }
        color = colors.get(obj.severity, 'gray')
        return format_html(
            '<span style="color: {}; font-weight: bold;">{}</span>',
            color,
            obj.get_severity_display()
        )
    severity_badge.short_description = 'Severity'
    
    def mark_resolved(self, request, queryset):
        """Bulk action to mark alerts resolved"""
        from django.utils import timezone
        updated = queryset.filter(is_resolved=False).update(
            is_resolved=True,
            resolved_at=timezone.now()
        )
        self.message_user(request, f'{updated} alerts marked as resolved')
    mark_resolved.short_description = 'Mark selected alerts as resolved'


# ============================================================================
# A/B TEST ADMIN
# ============================================================================

@admin.register(ABTest)
class ABTestAdmin(admin.ModelAdmin):
    list_display = [
        'name', 'hotel', 'test_id', 'status_badge',
        'start_date', 'uplift_pct', 'is_significant'
    ]
    list_filter = ['status', 'start_date', 'is_significant']
    readonly_fields = ['test_id', 'created_at']
    search_fields = ['name', 'hotel__name']
    date_hierarchy = 'start_date'
    
    fieldsets = (
        ('Test Info', {
            'fields': ('test_id', 'name', 'hotel', 'description')
        }),
        ('Strategies', {
            'fields': ('control_strategy', 'treatment_strategy')
        }),
        ('Duration', {
            'fields': ('start_date', 'end_date', 'planned_duration_days')
        }),
        ('Results', {
            'fields': (
                'status', 'control_avg_revenue', 'treatment_avg_revenue',
                'uplift_pct', 'p_value', 'is_significant'
            )
        }),
        ('Timestamps', {
            'fields': ('created_at',),
            'classes': ('collapse',)
        }),
    )
    
    def status_badge(self, obj):
        colors = {
            'running': 'blue',
            'completed': 'green',
            'cancelled': 'red'
        }
        color = colors.get(obj.status, 'gray')
        return format_html(
            '<span style="color: {}; font-weight: bold;">{}</span>',
            color,
            obj.get_status_display()
        )
    status_badge.short_description = 'Status'


# ============================================================================
# A/B TEST ASSIGNMENT ADMIN (Inline)
# ============================================================================

class ABTestAssignmentInline(admin.TabularInline):
    model = ABTestAssignment
    extra = 0
    readonly_fields = ['assigned_at']
    fields = ['booking', 'group', 'assigned_at']


# ============================================================================
# FEATURE ADMIN
# ============================================================================

@admin.register(Feature)
class FeatureAdmin(admin.ModelAdmin):
    list_display = ['name', 'data_type', 'version', 'is_active', 'created_at']
    list_filter = ['is_active', 'data_type', 'created_at']
    search_fields = ['name']
    readonly_fields = ['created_at', 'updated_at']
    
