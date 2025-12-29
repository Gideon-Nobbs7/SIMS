from drf_yasg.inspectors import SwaggerAutoSchema


class SwaggerDocs(SwaggerAutoSchema):
    def get_request_body_schema(self, serializer):
        return super().get_request_body_schema(serializer)
    
    def get_responses(self, *args, **kwargs):
        responses = super().get_responses(*args, **kwargs)
        responses_dict = {
            200: "Success",
            201: "Created",
            400: "Bad Request",
            401: "Unauthorised"
        }
        responses.update(responses_dict)
        return responses