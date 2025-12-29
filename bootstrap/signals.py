from django.db.models.signals import post_migrate
from django.dispatch import receiver

from .models import Relationship, SchoolClass


@receiver(post_migrate)
def create_school_classes(sender, **kwargs):
    # post signal to create class names when migration is run
    school_classes = ["Creche", "Nursery", "Kindergaten", "Baby Class", "Middle Class",
        "Primary One (P.1)", "Primary Two (P.2)", "Primary Three (P.3)", "Primary Four (P.4)", 
        "Primary Five (P.5)", "Primary Six (P.6)", "Primary Seven (P.7)", "Senior One (S.1)",
        "Senior Two (S.2)", "Senior Three (S.3)", "Senior Four (S.4)", "Senior Five (S.5)",
        "Senior Six (S.6)"
    ]
    
    existing_class_names = set(SchoolClass.objects.values_list("name", flat=True))
    updated_class_names = set(school_classes)

    classes_to_create = updated_class_names - existing_class_names
    for class_name in classes_to_create:
        SchoolClass.objects.create(name=class_name)
    
    classes_to_delete = existing_class_names - updated_class_names
    SchoolClass.objects.filter(name__in=classes_to_delete).delete()



@receiver(post_migrate)
def create_default_relationships(sender, **kwargs):
    # Only run this signal for the 'bootstrap' app sender
    if sender.name != 'bootstrap':
        return

    # List of default relationships to ensure exist
    default_relationships = [
        "Mother", "Father", "Brother", "Sister", "Uncle", "Auntie", 
        "Grand Father", "Grand Mother", "Step Father", "Step Mother", 
        "Guardian"
    ]
    
    # Get existing relationship names from the database
    existing_names = set(Relationship.objects.values_list("name", flat=True))
    updated_names = set(default_relationships)

    # Find which names need to be created (block=0 by default)
    names_to_create = updated_names - existing_names
    for name in names_to_create:
        Relationship.objects.create(name=name, block=0) # block=0 is the default

    # Find which names need to be deleted (if any were removed from the list above)
    names_to_delete = existing_names - updated_names
    if names_to_delete:
        Relationship.objects.filter(name__in=names_to_delete).delete()

    print(f"Relationships synced: Created {len(names_to_create)} records, Deleted {len(names_to_delete)} records.")