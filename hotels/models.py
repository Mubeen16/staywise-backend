from django.db import models
from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils import timezone

# ============================================================================
# CORE HOTEL & ROOM MANAGEMENT
# ============================================================================

class Hotel(models.Model):
    """Hotel information - core entity"""
    name = models.CharField(max_length=255)
    location = models.CharField(max_length=255)
    total_rooms = models.IntegerField(default=50, validators=[MinValueValidator(1)])
    manager = models.OneToOneField(User, on_delete=models.CASCADE, related_name='hotel')
    cost_per_room = models.DecimalField(
        max_digits=10, decimal_places=2, default=2000,
        validators=[MinValueValidator(0)],
        help_text="Operating cost per room per night"
    )
    
    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    # Settings
    is_active = models.BooleanField(default=True)
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['manager']),
            models.Index(fields=['is_active']),
        ]

    def __str__(self):
        return f"{self.name} ({self.location})"
    
    def get_occupancy_rate(self, date):
        """Calculate occupancy for a given date"""
        bookings = self.bookings.filter(
            check_in_date__lte=date,
            check_out_date__gt=date,
            is_cancelled=False
        ).count()
        return bookings / self.total_rooms if self.total_rooms > 0 else 0


class RoomType(models.Model):
    """Room types in a hotel (Deluxe, Standard, Suite, etc.)"""
    hotel = models.ForeignKey(Hotel, on_delete=models.CASCADE, related_name='room_types')
    name = models.CharField(max_length=100)
    count = models.IntegerField(validators=[MinValueValidator(1)])
    base_price = models.DecimalField(
        max_digits=10, decimal_places=2,
        validators=[MinValueValidator(0)],
        help_text="Standard nightly rate"
    )
    description = models.TextField(blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']
        unique_together = ['hotel', 'name']
        indexes = [
            models.Index(fields=['hotel']),
        ]

    def __str__(self):
        return f"{self.hotel.name} - {self.name}"


# ============================================================================
# BOOKING MANAGEMENT
# ============================================================================

class Booking(models.Model):
    """Hotel booking record - primary transaction"""
    GUEST_TYPES = [
        ('leisure', 'Leisure'),
        ('business', 'Business'),
        ('group', 'Group'),
    ]
    
    STATUS = [
        ('confirmed', 'Confirmed'),
        ('cancelled', 'Cancelled'),
        ('no_show', 'No Show'),
        ('completed', 'Completed'),
    ]

    # Foreign keys
    hotel = models.ForeignKey(Hotel, on_delete=models.CASCADE, related_name='bookings')
    room_type = models.ForeignKey(RoomType, on_delete=models.SET_NULL, null=True, related_name='bookings')
    
    # Booking dates
    booking_date = models.DateTimeField(auto_now_add=True)
    check_in_date = models.DateField()
    check_out_date = models.DateField()
    nights = models.IntegerField(validators=[MinValueValidator(1)], editable=False)
    
    # Guest information
    guest_name = models.CharField(max_length=255)
    guest_email = models.EmailField()
    guest_phone = models.CharField(max_length=20)
    
    # Booking characteristics (features for ML)
    occupancy_rate = models.FloatField(
        validators=[MinValueValidator(0), MaxValueValidator(1)],
        help_text="Hotel occupancy at time of booking (0-1)"
    )
    days_in_advance = models.IntegerField(
        validators=[MinValueValidator(0)],
        help_text="How many days in advance was this booked?"
    )
    guest_type = models.CharField(max_length=20, choices=GUEST_TYPES)
    is_repeat_guest = models.BooleanField(default=False)
    
    # Financial
    price_paid = models.DecimalField(
        max_digits=10, decimal_places=2,
        validators=[MinValueValidator(0)]
    )
    
    # Cancellation tracking
    status = models.CharField(max_length=20, choices=STATUS, default='confirmed')
    is_cancelled = models.BooleanField(default=False)
    cancellation_date = models.DateTimeField(null=True, blank=True)
    
    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-check_in_date']
        indexes = [
            models.Index(fields=['hotel', 'check_in_date']),
            models.Index(fields=['is_cancelled']),
            models.Index(fields=['check_in_date']),
            models.Index(fields=['status']),
        ]

    def __str__(self):
        return f"{self.guest_name} - {self.hotel.name} ({self.check_in_date})"

    def save(self, *args, **kwargs):
        # Auto-calculate nights
        if self.check_in_date and self.check_out_date:
            self.nights = (self.check_out_date - self.check_in_date).days
            if self.nights < 1:
                raise ValueError("Check-out must be after check-in")
        
        # Auto-mark cancellation
        if self.is_cancelled and not self.cancellation_date:
            self.cancellation_date = timezone.now()
            self.status = 'cancelled'
        
        super().save(*args, **kwargs)


# ============================================================================
# ML PREDICTIONS
# ============================================================================

class Prediction(models.Model):
    """ML prediction for a booking - output of our models"""
    booking = models.OneToOneField(
        Booking, on_delete=models.CASCADE, related_name='prediction'
    )
    
    # Predictions from models
    predicted_revenue = models.DecimalField(
        max_digits=10, decimal_places=2,
        help_text="Revenue predicted by XGBoost model"
    )
    predicted_cancellation_probability = models.FloatField(
        validators=[MinValueValidator(0), MaxValueValidator(1)],
        help_text="Probability guest will cancel (0-1) from LightGBM"
    )
    predicted_occupancy_forecast = models.FloatField(
        validators=[MinValueValidator(0), MaxValueValidator(1)],
        help_text="Predicted occupancy rate (0-1) from LSTM"
    )
    
    # Recommendations
    recommended_price = models.DecimalField(
        max_digits=10, decimal_places=2,
        help_text="Price optimized by our recommendation engine"
    )
    expected_revenue = models.DecimalField(
        max_digits=10, decimal_places=2,
        help_text="Expected revenue at recommended price"
    )
    price_uplift = models.DecimalField(
        max_digits=10, decimal_places=2, null=True,
        help_text="Difference between recommended and actual price"
    )
    
    # Model metadata
    model_version = models.CharField(max_length=50, default='v1.0')
    prediction_confidence = models.FloatField(
        default=0.85,
        validators=[MinValueValidator(0), MaxValueValidator(1)],
        help_text="Confidence score of prediction"
    )
    
    # Explainability
    top_features = models.JSONField(
        default=dict,
        help_text="Top 5 features influencing prediction (SHAP values)"
    )
    feature_importance = models.JSONField(
        default=dict,
        help_text="Detailed feature importance scores"
    )
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['created_at']),
            models.Index(fields=['model_version']),
        ]

    def __str__(self):
        return f"Prediction for {self.booking.id} - £{self.predicted_revenue}"
    
    def get_accuracy_vs_actual(self):
        """Compare prediction vs actual (after booking completes)"""
        if self.booking.status == 'completed':
            actual = self.booking.price_paid
            predicted = self.predicted_revenue
            return {
                'error': abs(actual - predicted),
                'error_pct': (abs(actual - predicted) / actual * 100) if actual > 0 else 0,
                'was_cancelled': self.booking.is_cancelled
            }
        return None


# ============================================================================
# MODEL PERFORMANCE & MONITORING
# ============================================================================

class ModelPerformance(models.Model):
    """Daily tracking of model accuracy and drift"""
    hotel = models.ForeignKey(
        Hotel, on_delete=models.CASCADE, related_name='performance_metrics'
    )
    
    # Date
    metric_date = models.DateField(auto_now_add=True)
    
    # Accuracy metrics (Revenue prediction)
    mae_revenue = models.FloatField(
        help_text="Mean Absolute Error for revenue prediction"
    )
    rmse_revenue = models.FloatField(
        help_text="Root Mean Squared Error for revenue"
    )
    r2_score = models.FloatField(
        help_text="R² score for revenue model"
    )
    mape_revenue = models.FloatField(
        default=0, help_text="Mean Absolute Percentage Error"
    )
    
    # Classification metrics (Cancellation prediction)
    cancellation_precision = models.FloatField()
    cancellation_recall = models.FloatField()
    cancellation_f1 = models.FloatField()
    cancellation_auc = models.FloatField(default=0)
    
    # Forecasting metrics (LSTM)
    forecast_mape = models.FloatField(
        default=0, help_text="Occupancy forecast accuracy"
    )
    
    # Data quality
    predictions_made = models.IntegerField(
        default=0, help_text="Number of predictions made"
    )
    data_drift_score = models.FloatField(
        default=0.0, help_text="Data distribution drift (0-1)"
    )
    concept_drift_detected = models.BooleanField(
        default=False, help_text="Were relationships broken?"
    )
    
    # Model info
    model_version = models.CharField(max_length=50)
    
    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-metric_date']
        unique_together = ['hotel', 'metric_date', 'model_version']
        indexes = [
            models.Index(fields=['hotel', 'metric_date']),
        ]

    def __str__(self):
        return f"{self.hotel.name} metrics - {self.metric_date}"


# ============================================================================
# DRIFT & ALERTS
# ============================================================================

class DriftAlert(models.Model):
    """Alert when model detects data/concept drift or performance issues"""
    ALERT_TYPES = [
        ('data_drift', 'Data Distribution Shift'),
        ('concept_drift', 'Concept Drift'),
        ('accuracy_drop', 'Model Accuracy Decreased'),
        ('anomaly', 'Anomalous Prediction'),
        ('retraining_failed', 'Retraining Failed'),
    ]
    
    SEVERITY = [
        (1, 'Low'),
        (2, 'Medium'),
        (3, 'High'),
    ]
    
    hotel = models.ForeignKey(
        Hotel, on_delete=models.CASCADE, related_name='drift_alerts'
    )
    alert_type = models.CharField(max_length=20, choices=ALERT_TYPES)
    severity = models.IntegerField(choices=SEVERITY)
    message = models.TextField()
    drift_score = models.FloatField(
        help_text="Drift magnitude (0-1)"
    )
    
    # Affected metric
    affected_metric = models.CharField(
        max_length=50, blank=True,
        help_text="Which metric drifted? e.g., 'occupancy_rate'"
    )
    
    # Resolution
    is_resolved = models.BooleanField(default=False)
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolution_notes = models.TextField(blank=True)
    
    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['hotel', 'is_resolved']),
            models.Index(fields=['severity']),
            models.Index(fields=['created_at']),
        ]

    def __str__(self):
        return f"{self.get_alert_type_display()} - {self.hotel.name}"
    
    def resolve(self, notes=""):
        """Mark alert as resolved"""
        self.is_resolved = True
        self.resolved_at = timezone.now()
        self.resolution_notes = notes
        self.save()


# ============================================================================
# EXPERIMENTATION (A/B Testing)
# ============================================================================

class ABTest(models.Model):
    """A/B test for price optimization strategies"""
    STATUS = [
        ('running', 'Running'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
    ]
    
    hotel = models.ForeignKey(
        Hotel, on_delete=models.CASCADE, related_name='ab_tests'
    )
    
    test_id = models.CharField(max_length=50, unique=True)
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    
    # Control vs Treatment
    control_strategy = models.CharField(max_length=50)  # "base_price", "dynamic"
    treatment_strategy = models.CharField(max_length=50)
    
    # Duration
    start_date = models.DateTimeField(auto_now_add=True)
    end_date = models.DateTimeField(null=True, blank=True)
    planned_duration_days = models.IntegerField(default=14)
    
    # Status
    status = models.CharField(max_length=20, choices=STATUS, default='running')
    
    # Results
    control_avg_revenue = models.DecimalField(
        max_digits=10, decimal_places=2, null=True
    )
    treatment_avg_revenue = models.DecimalField(
        max_digits=10, decimal_places=2, null=True
    )
    uplift_pct = models.FloatField(null=True)
    p_value = models.FloatField(null=True)
    is_significant = models.BooleanField(default=False)
    
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-start_date']

    def __str__(self):
        return f"{self.name} ({self.status})"


class ABTestAssignment(models.Model):
    """Track which group each booking belongs to"""
    GROUPS = [
        ('control', 'Control'),
        ('treatment', 'Treatment'),
    ]
    
    test = models.ForeignKey(ABTest, on_delete=models.CASCADE, related_name='assignments')
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name='test_assignments')
    group = models.CharField(max_length=20, choices=GROUPS)
    assigned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['test', 'booking']


# ============================================================================
# FEATURE STORE (Future enhancement)
# ============================================================================

class Feature(models.Model):
    """Versioned feature definitions for ML pipelines"""
    name = models.CharField(max_length=255, unique=True)
    description = models.TextField()
    data_type = models.CharField(max_length=50)  # "float", "int", "categorical"
    version = models.IntegerField(default=1)
    is_active = models.BooleanField(default=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.name} (v{self.version})"
# Create your models here.
