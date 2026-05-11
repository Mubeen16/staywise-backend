from django.shortcuts import render

from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.utils import timezone
from datetime import timedelta
import logging

from .models import (
    Hotel, RoomType, Booking, Prediction, ModelPerformance,
    DriftAlert, ABTest, ABTestAssignment, Feature
)
from .serializers import (
    HotelSerializer, RoomTypeSerializer,
    BookingListSerializer, BookingDetailSerializer, BookingCreateSerializer,
    PredictionSerializer, QuickPredictionRequestSerializer, QuickPredictionResponseSerializer,
    ModelPerformanceSerializer, DriftAlertSerializer,
    ABTestSerializer, FeatureSerializer
)

logger = logging.getLogger(__name__)


# ============================================================================
# HOTEL VIEWSET
# ============================================================================

class HotelViewSet(viewsets.ModelViewSet):
    """Hotel management endpoints"""
    serializer_class = HotelSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        """Only show user's own hotel"""
        return Hotel.objects.filter(manager=self.request.user)
    
    @action(detail=True, methods=['get'])
    def stats(self, request, pk=None):
        """Get hotel statistics"""
        hotel = self.get_object()
        today = timezone.now().date()
        
        bookings_today = Booking.objects.filter(
            hotel=hotel,
            check_in_date=today,
            is_cancelled=False
        ).count()
        
        revenue_today = Booking.objects.filter(
            hotel=hotel,
            check_in_date=today,
            is_cancelled=False
        ).aggregate(
            total=models.Sum('price_paid')
        )['total'] or 0
        
        return Response({
            'occupancy': hotel.get_occupancy_rate(today),
            'bookings_today': bookings_today,
            'revenue_today': revenue_today,
            'total_rooms': hotel.total_rooms,
            'cost_per_room': hotel.cost_per_room
        })


# ============================================================================
# ROOM TYPE VIEWSET
# ============================================================================

class RoomTypeViewSet(viewsets.ModelViewSet):
    """Room type management"""
    serializer_class = RoomTypeSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        hotel_id = self.request.query_params.get('hotel_id')
        if hotel_id:
            return RoomType.objects.filter(hotel_id=hotel_id)
        return RoomType.objects.none()


# ============================================================================
# BOOKING VIEWSET
# ============================================================================

class BookingViewSet(viewsets.ModelViewSet):
    """Booking management with auto-predictions"""
    permission_classes = [IsAuthenticated]
    
    def get_serializer_class(self):
        if self.action == 'create':
            return BookingCreateSerializer
        elif self.action == 'retrieve':
            return BookingDetailSerializer
        return BookingListSerializer
    
    def get_queryset(self):
        user = self.request.user
        hotel = Hotel.objects.filter(manager=user).first()
        if hotel:
            return Booking.objects.filter(hotel=hotel).select_related(
                'room_type', 'prediction'
            ).order_by('-check_in_date')
        return Booking.objects.none()
    
    def perform_create(self, serializer):
        """Auto-generate predictions when booking created"""
        booking = serializer.save()
        
        try:
            # Import ML modules (we'll create these in Week 2)
            from ml.predict import predict_on_request
            from ml.optimize import recommend_price_for_demand
            from ml.explain import get_feature_importance
            
            # Get predictions
            predictions = predict_on_request(booking)
            
            # Recommend price
            recommended_price, expected_revenue = recommend_price_for_demand(
                demand=predictions['occupancy_forecast'],
                base_price=float(booking.room_type.base_price),
                cost_per_room=float(booking.hotel.cost_per_room)
            )
            
            # Get feature importance
            top_features = get_feature_importance(booking)
            
            # Save prediction
            Prediction.objects.create(
                booking=booking,
                predicted_revenue=predictions['revenue'],
                predicted_cancellation_probability=predictions['cancellation_prob'],
                predicted_occupancy_forecast=predictions['occupancy_forecast'],
                recommended_price=recommended_price,
                expected_revenue=expected_revenue,
                price_uplift=recommended_price - booking.price_paid,
                top_features=top_features,
                model_version='v1.0',
                prediction_confidence=0.87
            )
            
            logger.info(f"Prediction created for booking {booking.id}")
        except Exception as e:
            logger.error(f"Prediction error for booking {booking.id}: {str(e)}")
    
    @action(detail=False, methods=['post'])
    def quick_predict(self, request):
        """Quick prediction without creating booking"""
        serializer = QuickPredictionRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        try:
            from ml.predict import predict_on_request
            from ml.optimize import recommend_price_for_demand
            
            features = {
                'check_in_date': serializer.validated_data['check_in_date'],
                'check_out_date': serializer.validated_data['check_out_date'],
                'occupancy_rate': serializer.validated_data['occupancy_rate'],
                'days_in_advance': serializer.validated_data['days_in_advance'],
                'guest_type': serializer.validated_data['guest_type'],
            }
            
            predictions = predict_on_request(features, is_quick=True)
            
            recommended_price, expected_revenue = recommend_price_for_demand(
                demand=predictions['occupancy_forecast'],
                base_price=8000,
                cost_per_room=2000
            )
            
            response_data = {
                'predicted_revenue': predictions['revenue'],
                'predicted_cancellation_probability': predictions['cancellation_prob'],
                'predicted_occupancy_forecast': predictions['occupancy_forecast'],
                'recommended_price': recommended_price,
                'expected_revenue': expected_revenue,
                'price_uplift': recommended_price - 8000,
                'top_features': {},
                'model_version': 'v1.0',
                'confidence': 0.87
            }
            
            response_serializer = QuickPredictionResponseSerializer(response_data)
            return Response(response_serializer.data, status=status.HTTP_200_OK)
        
        except Exception as e:
            logger.error(f"Quick predict error: {str(e)}")
            return Response(
                {'error': 'Prediction failed'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    @action(detail=False, methods=['get'])
    def cancelled(self, request):
        """Get cancelled bookings"""
        cancelled = self.get_queryset().filter(is_cancelled=True)
        serializer = self.get_serializer(cancelled, many=True)
        return Response(serializer.data)


# ============================================================================
# PREDICTION VIEWSET
# ============================================================================

class PredictionViewSet(viewsets.ReadOnlyModelViewSet):
    """Predictions (read-only)"""
    serializer_class = PredictionSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        user = self.request.user
        hotel = Hotel.objects.filter(manager=user).first()
        if hotel:
            return Prediction.objects.filter(
                booking__hotel=hotel
            ).select_related('booking').order_by('-created_at')
        return Prediction.objects.none()
    
    @action(detail=False, methods=['get'])
    def recent(self, request):
        """Get predictions from last 7 days"""
        seven_days_ago = timezone.now() - timedelta(days=7)
        predictions = self.get_queryset().filter(created_at__gte=seven_days_ago)[:20]
        serializer = self.get_serializer(predictions, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def accuracy(self, request):
        """Show prediction accuracy vs actual"""
        predictions = self.get_queryset().filter(booking__status='completed')
        
        accuracies = []
        for pred in predictions:
            accuracy = pred.get_accuracy_vs_actual()
            if accuracy:
                accuracies.append(accuracy)
        
        if accuracies:
            avg_error = sum(a['error_pct'] for a in accuracies) / len(accuracies)
            return Response({
                'average_error_pct': avg_error,
                'total_completed': len(accuracies),
                'samples': accuracies[:10]
            })
        
        return Response({'message': 'No completed bookings yet'})


# ============================================================================
# MODEL PERFORMANCE VIEWSET
# ============================================================================

class ModelPerformanceViewSet(viewsets.ReadOnlyModelViewSet):
    """Model performance metrics"""
    serializer_class = ModelPerformanceSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        user = self.request.user
        hotel = Hotel.objects.filter(manager=user).first()
        if hotel:
            return ModelPerformance.objects.filter(
                hotel=hotel
            ).order_by('-metric_date')
        return ModelPerformance.objects.none()
    
    @action(detail=False, methods=['get'])
    def current(self, request):
        """Get latest performance metrics"""
        user = self.request.user
        hotel = Hotel.objects.filter(manager=user).first()
        if not hotel:
            return Response(
                {'detail': 'No hotel found'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        latest = ModelPerformance.objects.filter(
            hotel=hotel
        ).latest('metric_date')
        serializer = self.get_serializer(latest)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def trend(self, request):
        """Get 30-day performance trend"""
        thirty_days_ago = timezone.now().date() - timedelta(days=30)
        metrics = self.get_queryset().filter(
            metric_date__gte=thirty_days_ago
        ).order_by('metric_date')
        
        serializer = self.get_serializer(metrics, many=True)
        return Response(serializer.data)


# ============================================================================
# DRIFT ALERT VIEWSET
# ============================================================================

class DriftAlertViewSet(viewsets.ModelViewSet):
    """Drift alerts"""
    serializer_class = DriftAlertSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        user = self.request.user
        hotel = Hotel.objects.filter(manager=user).first()
        if hotel:
            return DriftAlert.objects.filter(
                hotel=hotel
            ).order_by('-created_at')
        return DriftAlert.objects.none()
    
    @action(detail=True, methods=['post'])
    def resolve(self, request, pk=None):
        """Mark alert as resolved"""
        alert = self.get_object()
        alert.resolve(notes=request.data.get('notes', ''))
        
        serializer = self.get_serializer(alert)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def unresolved(self, request):
        """Get unresolved alerts"""
        alerts = self.get_queryset().filter(is_resolved=False)
        serializer = self.get_serializer(alerts, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def critical(self, request):
        """Get critical severity alerts"""
        alerts = self.get_queryset().filter(severity=3, is_resolved=False)
        serializer = self.get_serializer(alerts, many=True)
        return Response(serializer.data)


# ============================================================================
# A/B TEST VIEWSET
# ============================================================================

class ABTestViewSet(viewsets.ModelViewSet):
    """A/B testing for pricing strategies"""
    serializer_class = ABTestSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        user = self.request.user
        hotel = Hotel.objects.filter(manager=user).first()
        if hotel:
            return ABTest.objects.filter(hotel=hotel).order_by('-start_date')
        return ABTest.objects.none()


# ============================================================================
# FEATURE VIEWSET
# ============================================================================

class FeatureViewSet(viewsets.ReadOnlyModelViewSet):
    """Feature definitions for ML"""
    serializer_class = FeatureSerializer
    permission_classes = [IsAuthenticated]
    queryset = Feature.objects.filter(is_active=True)
    