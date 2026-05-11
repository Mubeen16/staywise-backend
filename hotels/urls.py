from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'hotels', views.HotelViewSet, basename='hotel')
router.register(r'room-types', views.RoomTypeViewSet, basename='room-type')
router.register(r'bookings', views.BookingViewSet, basename='booking')
router.register(r'predictions', views.PredictionViewSet, basename='prediction')
router.register(r'model-performance', views.ModelPerformanceViewSet, basename='model-performance')
router.register(r'drift-alerts', views.DriftAlertViewSet, basename='drift-alert')
router.register(r'ab-tests', views.ABTestViewSet, basename='ab-test')
router.register(r'features', views.FeatureViewSet, basename='feature')

urlpatterns = [
    path('api/', include(router.urls)),
]