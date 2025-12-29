from django.contrib import admin

from .models import *

admin.site.register(ClassList)
# admin.site.register(StudentClassAssignment)
admin.site.register(SubjectTeacher)
admin.site.register(TeacherContentMaterial)
admin.site.register(CapacityDashboard)
admin.site.register(ContentApproval)
admin.site.register(Scoresheet)
