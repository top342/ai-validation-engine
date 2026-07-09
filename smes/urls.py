from rest_framework.routers import DefaultRouter

from .views import SMEViewSet

router = DefaultRouter()
router.register("smes", SMEViewSet, basename="sme")

urlpatterns = router.urls
