from rest_framework import serializers

from .models import *


class SchoolClassSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(required=False)
    classGroup = serializers.ChoiceField(
        source="class_group",
        choices=CLASS_GROUP
    )
    teacherID = serializers.PrimaryKeyRelatedField(
        source="teacher", 
        queryset=User.objects.all(),
        required=False
    )
    teacherName = serializers.CharField(source="teacher.full_name", read_only=True)
    class Meta:
        model = SchoolClass
        fields = ["id", "name", "classGroup", "teacherID", "teacherName"]
    
    def create(self, validated_data):
        id = validated_data.pop("id", None)

        obj, created = SchoolClass.objects.update_or_create(
            id=id,
            defaults=validated_data
        )
        return obj
    

class StreamSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(required=False)
    class Meta:
        model = Stream
        fields = ["id", "name"]

    def create(self, validated_data):
        id = validated_data.pop("id", None)
        obj, created = Stream.objects.update_or_create(
            id=id,
            defaults=validated_data
        )
        return obj

        
class NationalitySerializer(serializers.ModelSerializer):
    
    class Meta:
        model = Nationality
        fields = ["id", "country", "nationality"]


class RelationshipSerializer(serializers.ModelSerializer):
    class Meta:
        model = Relationship
        fields = ["id", "name", "block"]


class KlassStatusTransitionSerializer(serializers.ModelSerializer):
    klassID = serializers.PrimaryKeyRelatedField(
        source="klass", queryset=SchoolClass.objects.all())
    klass = serializers.CharField(source="klass.name", read_only=True)

    class Meta:
        model = KlassStatusTransition
        fields = ["id", "klass", "klassID", "current_status", "can_change_to"]


class NormalStatusTransitionSerializer(serializers.ModelSerializer):
    class Meta:
        model = NormalStatusTransition
        fields = ["id", "current_status", "can_change_to"]

class SubjectSerializer(serializers.ModelSerializer):
    subjectType = serializers.ChoiceField(
        source="subject_type",
        choices=Subject.SUBJECT_TYPES
    )
    
    class Meta:
        model = Subject
        fields = ["id", "name", "subjectType", "for_interview"]


class StatusSerializer(serializers.ModelSerializer):

    class Meta:
        model = StatusModel
        fields = ["id", "status", "lock_form", "show_score_btn"]


class BootstrapRuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = BootstrapRule
        fields = ["id", "method", "endpoint", "block"]


class BootstrapRuleTableSerializer(serializers.ModelSerializer):
    class Meta:
        model = BootstrapRuleTable
        fields = ["id", "table_name", "alias", "block"]


BOOTSTRAPTABLE_SERIALIZER_REGISTRY = {
    "SchoolClass": SchoolClassSerializer,
    "KlassStatusTransition": KlassStatusTransitionSerializer,
    "Nationality": NationalitySerializer,
    "Subject": SubjectSerializer,
    "StatusModel": StatusSerializer,
}