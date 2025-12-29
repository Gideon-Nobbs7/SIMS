from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework.decorators import api_view
from rest_framework.response import Response


class WebSocketDocumentationView:
    
    @swagger_auto_schema(
        method='get',
        operation_id='websocket_driver_trip_tracking',
        operation_description="""
        ## WebSocket Endpoint for Driver Trip GPS Tracking
                
        ### Connection:
        ```javascript
        const ws = new WebSocket('wss://edutest.vincita-sys.com/ws/trip/{trip_id}/?token={jwt_access_token}');
        ```
        
        ### Authentication:
        Include JWT token in the query string: `?token=your_jwt_access_token`
        
        ### Send Driver Trip information. The current format is the db schema. It might be changed:
        ```json
        {
            "latitude": 5.6037,
            "longitude": -0.1870,
            "speed": 45.5,
            "bus_id": "bus-id"
        }
        ```
        
        ### All Clients receive:
        ```json
        {
            "type": "location_update",
            "latitude": "5.6037",
            "longitude": "-0.1870",
            "speed": "45.5",
            "timestamp": "2024-11-27T10:30:00Z",
            "bus_id": "bus-id"
        }
        ```
        
        ### Error Codes:
        - 4001: Missing token
        - 4002: Invalid token
        - 4003: Unauthorized: Will implement driver and user permissions later
        """,
        tags=['Driver Trip WebSocket Endpoint Docs'],
        manual_parameters=[
            openapi.Parameter(
                'trip_id',
                openapi.IN_PATH,
                description="Trip UUID to track",
                type=openapi.TYPE_STRING,
                required=True
            ),
            openapi.Parameter(
                'token',
                openapi.IN_QUERY,
                description="JWT access token",
                type=openapi.TYPE_STRING,
                required=True
            ),
        ],
        responses={
            101: openapi.Response(
                description='Switching Protocols - WebSocket connection established',
            ),
            200: openapi.Response(
                description='Websocket Docs',
                schema=openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'type': openapi.Schema(type=openapi.TYPE_STRING, example='location_update'),
                        'latitude': openapi.Schema(type=openapi.TYPE_STRING, example='5.6037'),
                        'longitude': openapi.Schema(type=openapi.TYPE_STRING, example='-0.1870'),
                        'speed': openapi.Schema(type=openapi.TYPE_STRING, example='45.5'),
                        'timestamp': openapi.Schema(type=openapi.TYPE_STRING, example='2024-11-27T10:30:00Z'),
                        'trip_id': openapi.Schema(type=openapi.TYPE_STRING, example='id'),
                    }
                )
            ),
            4001: 'Missing authentication token',
            4002: 'Invalid or expired token',
            4003: 'User unauthorized',
        }
    )
    @api_view(['GET'])
    def trip_tracking_docs(request, trip_id):
        """
        WebSocket Driver Trip Tracking Docs
        
        Documentation only endpoint. 
        Use this WebSocket connection at: wss://edutest.vincita-sys.com/ws/trip/{trip_id}/?token={jwt_access_token}
        Admins should access the websocket connection at wss://edutest.vincita-sys.com/ws/trips/monitor/?token={jwt_access_token} 
        """
        return Response({
            'message': 'Driver Trip WebSocket endpoint. Use WS/WSS protocol',
            'websocket_url': f'wss://edutest.vincita-sys.com/ws/trip/{trip_id}/?token=jwt_access_token',
            'authentication': 'Include JWT token in query string: ?token={jwt_access_token}',
            'example_send': {
                'latitude': 5.6037,
                'longitude': -0.1870,
                'speed': 45.5,
                'bus_id': 'bus-uuid'
            },
            'example_receive': {
                'type': 'location_update',
                'latitude': '5.6037',
                'longitude': '-0.1870',
                'speed': '45.5',
                'timestamp': '2024-11-27T10:30:00Z',
                'bus_id': 'bus-uuid'
            }
        })