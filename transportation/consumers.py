import json
import logging
from decimal import Decimal
from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from django.db.models import Q
from django.utils import timezone
from django.utils.decorators import method_decorator

# from rbac.decorators import require_role
from rbac.utils import get_user_from_token

from .models import Bus, GPSTracking, Onboarding, StudentTransportBooking, Trip

logger = logging.getLogger(__name__)


# @method_decorator(require_role("Admin", "Driver"), name="dispatch")
class GPSTrackingConsumer(AsyncWebsocketConsumer):
    """
    Websocket consumer for real time GPS tracking of driver's location
    """

    async def connect(self):
        user = self.scope["user"]

        if not user or user.is_anonymous:
            await self.close(code=4002)
            return
        
        self.user = user
        self.trip_id = self.scope["url_route"]["kwargs"]["trip_id"]
        self.room_group_name = f"trip_{self.trip_id}"

        if not user.is_staff or user.is_superuser:
            is_ongoing = await self.get_ongoing_trip(self.trip_id)
            if not is_ongoing:
                await self.close(code=4004)
                return

        has_permission = await self.check_trip_permissions(user, self.trip_id)
        if not has_permission:
            await self.close(code=4003)
            return

        await self.channel_layer.group_add(
            self.room_group_name, 
            self.channel_name
        )

        await self.accept()

        await self.send(text_data=json.dumps({
            "type": "connection_established",
            "message": f"Connected to trip {self.trip_id}",
            "user": user.email
        }))
    
    async def disconnect(self, code):
        if hasattr(self, "room_group_name"):
            await self.channel_layer.group_discard(
                self.room_group_name,
                self.channel_name
            )
    
    async def receive(self, text_data):
        try:
            data = json.loads(text_data)

            latitude = data.get("latitude")
            longitude = data.get("longitude")
            trip_id = data.get("trip_id") or data.get("tripID")
            bus_id = data.get("bus_id", 0)  # Default to 0 if not provided

            if not all([trip_id, latitude, longitude]):
                await self.send(text_data=json.dumps({
                    'type': 'error',
                    'message': 'Missing required fields: trip_id, latitude, longitude, bus_id'
                }))
                return

            # Send data to connected clients
            await self.channel_layer.group_send(
                self.room_group_name, 
                {
                    "type": "location_update",
                    "latitude": str(latitude),
                    "longitude": str(longitude),
                    "timestamp": timezone.now().isoformat(),
                    "trip_id": trip_id,
                    "bus_id": bus_id
                }
            )

            # send to connected admins
            await self.channel_layer.group_send(
                "all_trips",
                {
                    "type": "admin_location_update",
                    "latitude": str(latitude),
                    "longitude": str(longitude),
                    "timestamp": timezone.now().isoformat(),
                    "trip_id": trip_id,
                    "bus_id": bus_id
                }
            )

            # Save to database
            await self.save_gps_data(
                trip_id=trip_id,
                latitude=latitude,
                longitude=longitude,
            )
        
        except Exception as e:
            logger.error(f"Error in receive: {e}")
            await self.send(text_data=json.dumps({
                "type": "error",
                "message": str(e)
            }))
    
    async def location_update(self, event):
        await self.send(text_data=json.dumps({
            "type": "location_update",
            "latitude": event["latitude"],
            "longitude": event["longitude"],
            "timestamp": event["timestamp"],
            "trip_id": event["trip_id"],
            "bus_id": event["bus_id"]
        }))
    
    @database_sync_to_async
    def get_ongoing_trip(self, trip_id):
        try:
            return Trip.objects.filter(
                id=trip_id, status="Ongoing"
            ).exists()
        except Trip.DoesNotExist:
            pass

    @database_sync_to_async
    def save_gps_data(self, trip_id, latitude, longitude):
        try:
            trip = Trip.objects.get(id=trip_id)
            GPSTracking.objects.create(
                trip=trip,
                latitude=latitude,
                longitude=longitude,
                timestamp=timezone.now()
            )
        except Trip.DoesNotExist:
            logger.error(f"Trip {trip_id} not found")
        except Exception as e:
            logger.error(f"Error saving GPS data: {e}")
        
    async def get_token_from_scope(self):
        """
        Extracts JWT token from Websocket query string
        Supports: ?token=xxx or ?auth=xxx 
        """
        query_string = self.scope["query_string"].decode()
        query_params = parse_qs(query_string)
        token = query_params.get("token", query_params.get("auth", [None]))[0]

        if token:
            token = token.replace("Bearer ", "").replace("bearer ", "")
        return token
    
    @database_sync_to_async
    def get_user_from_token(self, token):
        try:
           return get_user_from_token(token)
        except:
            return None 

    @database_sync_to_async
    def check_trip_permissions(self, user, trip_id):
        
        if user.is_staff or user.is_superuser:
            return True
        
        try:
            driver_trip = Trip.objects.get(id=trip_id)
            if driver_trip.driver_bus_route.driver == user:
                return True
            
            # Check if user is a student on this trip
            student_bookings = StudentTransportBooking.objects.filter(
                stop__route=driver_trip.driver_bus_route.route,
                student__admission_id__user=user
            )
            if student_bookings.exists():
                return True
                
        except Trip.DoesNotExist:
            pass
        except Exception as e:
            pass
        return False