from rest_framework import serializers
from .models import (
    Hotel, RoomType, Booking, Prediction, ModelPerformance, 
    DriftAlert, ABTest, ABTestAssignment, Feature
)
from django.contrib.auth.models import User


# ============================================================================
# USER SERIALIZERS
# ============================================================================

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name']
        read_only_fields = ['id']


# ============================================================================
# HOTEL SERIALIZERS
# ============================================================================

class HotelSerializer(serializers.ModelSerializer):
    manager_name = serializers.CharField(source='manager.get_full_name', read_only=True)
    manager_email = serializers.CharField(source='manager.email', read_only=True)
    current_occupancy = serializers.SerializerMethodField()
    
    class Meta:
        model = Hotel
        fields = [
            'id', 'name', 'location', 'total_rooms', 'cost_per_room',
            'manager', 'manager_name', 'manager_email', 'current_occupancy',
            'is_active', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']
    
    def get_current_occupancy(self, obj):
        """Calculate today's occupancy"""
        from django.utils import timezone
        today = timezone.now().date()
        return obj.get_occupancy_rate(today)


class RoomTypeSerializer(serializers.ModelSerializer):
    hotel_name = serializers.CharField(source='hotel.name', read_only=True)
    
    class Meta:
        model = RoomType
        fields = [
            'id', 'hotel', 'hotel_name', 'name', 'count', 'base_price',
            'description', 'created_at'
        ]
        read_only_fields = ['id', 'created_at']


# ============================================================================
# BOOKING SERIALIZERS
# ============================================================================

class BookingListSerializer(serializers.ModelSerializer):
    """Simplified booking for list view"""
    room_type_name = serializers.CharField(source='room_type.name', read_only=True)
    hotel_name = serializers.CharField(source='hotel.name', read_only=True)
    has_prediction = serializers.SerializerMethodField()
    
    class Meta:
        model = Booking
        fields = [
            'id', 'hotel', 'hotel_name', 'room_type', 'room_type_name',
            'guest_name', 'check_in_date', 'check_out_date', 'nights',
            'status', 'price_paid', 'has_prediction', 'created_at'
        ]
        read_only_fields = ['id', 'created_at', 'nights']
    
    def get_has_prediction(self, obj):
        return hasattr(obj, 'prediction')


class BookingDetailSerializer(serializers.ModelSerializer):
    """Full booking details with prediction"""
    room_type_name = serializers.CharField(source='room_type.name', read_only=True)
    hotel_name = serializers.CharField(source='hotel.name', read_only=True)
    prediction = serializers.SerializerMethodField()
    
    class Meta:
        model = Booking
        fields = [
            'id', 'hotel', 'hotel_name', 'room_type', 'room_type_name',
            'booking_date', 'check_in_date', 'check_out_date', 'nights',
            'guest_name', 'guest_email', 'guest_phone',
            'occupancy_rate', 'days_in_advance', 'guest_type', 'is_repeat_guest',
            'price_paid', 'status', 'is_cancelled', 'cancellation_date',
            'prediction', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'booking_date', 'created_at', 'updated_at', 'nights']
    
    def get_prediction(self, obj):
        """Include prediction if exists"""
        if hasattr(obj, 'prediction'):
            return PredictionSerializer(obj.prediction).data
        return None
    
    def validate(self, data):
        """Validate booking dates"""
        check_in = data.get('check_in_date')
        check_out = data.get('check_out_date')
        
        if check_in and check_out and check_in >= check_out:
            raise serializers.ValidationError("Check-out must be after check-in")
        
        return data


class BookingCreateSerializer(serializers.ModelSerializer):
    """For creating bookings with auto-prediction"""
    
    class Meta:
        model = Booking
        fields = [
            'hotel', 'room_type', 'check_in_date', 'check_out_date',
            'guest_name', 'guest_email', 'guest_phone',
            'occupancy_rate', 'days_in_advance', 'guest_type', 'is_repeat_guest',
            'price_paid'
        ]
    
    def validate_occupancy_rate(self, value):
        if not (0 <= value <= 1):
            raise serializers.ValidationError("Occupancy rate must be between 0 and 1")
        return value
    
    def validate(self, data):
        if data['check_in_date'] >= data['check_out_date']:
            raise serializers.ValidationError("Check-out must be after check-in")
        return data


# ============================================================================
# PREDICTION SERIALIZERS
# ============================================================================

class PredictionSerializer(serializers.ModelSerializer):
    booking_details = BookingListSerializer(source='booking', read_only=True)
    revenue_error = serializers.SerializerMethodField()
    
    class Meta:
        model = Prediction
        fields = [
            'id', 'booking', 'booking_details',
            'predicted_revenue', 'predicted_cancellation_probability',
            'predicted_occupancy_forecast', 'recommended_price',
            'expected_revenue', 'price_uplift',
            'model_version', 'prediction_confidence',
            'top_features', 'feature_importance',
            'revenue_error', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']
    
    def get_revenue_error(self, obj):
        """Show accuracy after booking completes"""
        accuracy = obj.get_accuracy_vs_actual()
        return accuracy


class QuickPredictionRequestSerializer(serializers.Serializer):
    """Request for quick prediction without creating booking"""
    room_type = serializers.CharField(max_length=100)
    check_in_date = serializers.DateField()
    check_out_date = serializers.DateField()
    occupancy_rate = serializers.FloatField(min_value=0, max_value=1)
    days_in_advance = serializers.IntegerField(min_value=0)
    guest_type = serializers.ChoiceField(choices=['leisure', 'business', 'group'])
    competitor_price = serializers.DecimalField(
        max_digits=10, decimal_places=2, required=False
    )

    def validate(self, data):
        if data['check_in_date'] >= data['check_out_date']:
            raise serializers.ValidationError("Check-out must be after check-in")
        return data


class QuickPredictionResponseSerializer(serializers.Serializer):
    """Response for quick prediction"""
    predicted_revenue = serializers.DecimalField(max_digits=10, decimal_places=2)
    predicted_cancellation_probability = serializers.FloatField()
    predicted_occupancy_forecast = serializers.FloatField()
    recommended_price = serializers.DecimalField(max_digits=10, decimal_places=2)
    expected_revenue = serializers.DecimalField(max_digits=10, decimal_places=2)
    price_uplift = serializers.DecimalField(max_digits=10, decimal_places=2)
    top_features = serializers.JSONField()
    model_version = serializers.CharField()
    confidence = serializers.FloatField()


# ============================================================================
# MODEL PERFORMANCE SERIALIZERS
# ============================================================================

class ModelPerformanceSerializer(serializers.ModelSerializer):
    hotel_name = serializers.CharField(source='hotel.name', read_only=True)
    
    class Meta:
        model = ModelPerformance
        fields = [
            'id', 'hotel', 'hotel_name', 'metric_date',
            'mae_revenue', 'rmse_revenue', 'r2_score', 'mape_revenue',
            'cancellation_precision', 'cancellation_recall', 'cancellation_f1',
            'cancellation_auc', 'forecast_mape',
            'predictions_made', 'data_drift_score', 'concept_drift_detected',
            'model_version', 'created_at'
        ]
        read_only_fields = ['id', 'metric_date', 'created_at']


# ============================================================================
# DRIFT ALERT SERIALIZERS
# ============================================================================

class DriftAlertSerializer(serializers.ModelSerializer):
    hotel_name = serializers.CharField(source='hotel.name', read_only=True)
    alert_type_display = serializers.CharField(source='get_alert_type_display', read_only=True)
    severity_display = serializers.CharField(source='get_severity_display', read_only=True)
    
    class Meta:
        model = DriftAlert
        fields = [
            'id', 'hotel', 'hotel_name',
            'alert_type', 'alert_type_display',
            'severity', 'severity_display',
            'message', 'drift_score', 'affected_metric',
            'is_resolved', 'resolution_notes',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


# ============================================================================
# A/B TEST SERIALIZERS
# ============================================================================

class ABTestAssignmentSerializer(serializers.ModelSerializer):
    booking_details = BookingListSerializer(source='booking', read_only=True)
    
    class Meta:
        model = ABTestAssignment
        fields = ['id', 'test', 'booking', 'booking_details', 'group', 'assigned_at']
        read_only_fields = ['id', 'assigned_at']


class ABTestSerializer(serializers.ModelSerializer):
    hotel_name = serializers.CharField(source='hotel.name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    assignments = ABTestAssignmentSerializer(many=True, read_only=True)
    
    class Meta:
        model = ABTest
        fields = [
            'id', 'test_id', 'hotel', 'hotel_name',
            'name', 'description',
            'control_strategy', 'treatment_strategy',
            'start_date', 'end_date', 'planned_duration_days',
            'status', 'status_display',
            'control_avg_revenue', 'treatment_avg_revenue',
            'uplift_pct', 'p_value', 'is_significant',
            'assignments', 'created_at'
        ]
        read_only_fields = [
            'id', 'test_id', 'created_at',
            'control_avg_revenue', 'treatment_avg_revenue',
            'uplift_pct', 'p_value', 'is_significant'
        ]


# ============================================================================
# FEATURE SERIALIZERS
# ============================================================================

class FeatureSerializer(serializers.ModelSerializer):
    class Meta:
        model = Feature
        fields = [
            'id', 'name', 'description', 'data_type', 'version',
            'is_active', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']
        