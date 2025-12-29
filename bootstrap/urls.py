from django.urls import include, path
from rest_framework.routers import DefaultRouter

from bootstrap.views import (bootstrap_view, klass_status_transition,
                             nations_view, relationship, school_class,
                             status_view, stream, subject_view)

router = DefaultRouter(trailing_slash=False)
router.register(r"nations", nations_view.NationalityViewSet, basename="nation")
router.register(r"relationship", relationship.RelationshipViewSet, basename="relationship")
router.register(r"klass", school_class.SchoolClassViewSet, basename="klass")
router.register(r"status", status_view.StatusViewSet, basename="status")
router.register(r"stream", stream.StreamViewSet, basename="stream")
router.register(r"subject", subject_view.SubjectViewSet, basename="subject")
router.register(r"setup", bootstrap_view.BootstrapSetupView, basename="setup")
router.register(
    r"status-transition", 
    klass_status_transition.KlassStatusTransitionViewSet, 
    basename="status_transition"
)


urlpatterns = [
    path("", include(router.urls)),
    path("nullable/klass", klass_status_transition.NullableKlassStatusView.as_view(), name="nullable_klass")
]

