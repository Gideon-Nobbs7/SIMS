from django.urls import include, path
from rest_framework.routers import DefaultRouter

from bot.views import (BotBrandViewSet, BotCategoryViewSet,
                       BotClearanceAssignmentViewSet, BotDistributionViewSet,
                       BotItemViewSet, BotPickupListViewSet,
                       BotPortalClearanceView, BotPortalSelectionView,
                       BotRequirementItemViewSet,
                       BotRequirementTemplateViewSet, BotSizeVariantViewSet)

router = DefaultRouter(trailing_slash=False)

# Admin/Management ViewSets
router.register(r'categories', BotCategoryViewSet, basename='bot_category')
router.register(r'items', BotItemViewSet, basename='bot_item')
router.register(r'brands', BotBrandViewSet, basename='bot_brand')
router.register(r'size-variants', BotSizeVariantViewSet, basename='bot_size_variant')
router.register(r'requirement-templates', BotRequirementTemplateViewSet, basename='bot_requirement_template')
router.register(r'requirement-items', BotRequirementItemViewSet, basename='bot_requirement_item')
router.register(r'clearance-assignments', BotClearanceAssignmentViewSet, basename='bot_clearance_assignment')

# Warehouse ViewSets
router.register(r'pickup-lists', BotPickupListViewSet, basename='bot_pickup_list')
router.register(r'distributions', BotDistributionViewSet, basename='bot_distribution')

urlpatterns = [
    # Portal endpoints (for parents/students)
    path('portal/clearance', BotPortalClearanceView.as_view(), name='bot_portal_clearance'),
    path('portal/selection', BotPortalSelectionView.as_view(), name='bot_portal_selection'),

    # Include router URLs
    path('', include(router.urls)),
]
