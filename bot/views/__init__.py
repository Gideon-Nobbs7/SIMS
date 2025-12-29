"""
BOT (Beginning of Term) Clearance Views

This module contains viewsets for the BOT clearance system:
- Admin views (bot_management.py): Categories, items, brands, templates, assignments
- Portal views (bot_portal.py): Parent selection, payment status
- Warehouse views (bot_warehouse.py): Pickup lists, distribution
"""

from .bot_management import (BotBrandViewSet, BotCategoryViewSet,
                             BotClearanceAssignmentViewSet, BotItemViewSet,
                             BotRequirementItemViewSet,
                             BotRequirementTemplateViewSet,
                             BotSizeVariantViewSet)
from .bot_portal import BotPortalClearanceView, BotPortalSelectionView
from .bot_warehouse import BotDistributionViewSet, BotPickupListViewSet

__all__ = [
    # Management views
    'BotCategoryViewSet',
    'BotItemViewSet',
    'BotBrandViewSet',
    'BotSizeVariantViewSet',
    'BotRequirementTemplateViewSet',
    'BotRequirementItemViewSet',
    'BotClearanceAssignmentViewSet',

    # Portal views
    'BotPortalClearanceView',
    'BotPortalSelectionView',

    # Warehouse views
    'BotPickupListViewSet',
    'BotDistributionViewSet',
]
