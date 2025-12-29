import json
import logging
from decimal import Decimal
from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from django.db.models import Q
from django.utils import timezone

from rbac.utils import get_user_from_token

from .models import Bus, GPSTracking, Onboarding, StudentTransportBooking, Trip


class TripMonitorConsumer(AsyncWebsocketConsumer):
    """
    Websocket consumer for admins for real time GPS tracking of driver's location
    """

    async def connect(self):
        user = self.scope["user"]

        if not user.is_staff or not user.is_superuser:
            await self.close(code=4003)
            return
        
        self.user = user
        self.room_group_name = "all_trips"

        await self.channel_layer.group_add(
            self.room_group_name,
            self.channel_name
        )

        await self.accept()
        await self.send(text_data=json.dumps({
            "type": "admin_connected",
            "message": "You are now monitoring all trips",
            "user": user.email
        }))

    async def disconnect(self, code):
        if hasattr(self, "room_group_name"):
            await self.channel_layer.group_discard(
                self.room_group_name,
                self.channel_name
            )

    async def admin_location_update(self, event):
        await self.send(text_data=json.dumps({
            "type": "admin_location_update",
            "latitude": event["latitude"],
            "longitude": event["longitude"],
            "timestamp": event["timestamp"],
            "trip_id": event["trip_id"],
            "bus_id": event["bus_id"]
        }))
