from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import User
from .models import Teacher, Attendance, TeacherSchedule

# 1. Configuration pour lier Teacher à User dans l'admin
class TeacherInline(admin.StackedInline):
    model = Teacher
    can_delete = False
    verbose_name_plural = 'Enseignants'
    fields = ('phone',)  # Champs supplémentaires à afficher

# 2. Étendre UserAdmin pour inclure Teacher
class CustomUserAdmin(UserAdmin):
    inlines = (TeacherInline,)
    list_display = ('username', 'email', 'first_name', 'last_name', 'is_staff', 'get_phone')
    list_select_related = ('teacher',)
    
    def get_phone(self, instance):
        return instance.teacher.phone if hasattr(instance, 'teacher') else ''
    get_phone.short_description = 'Téléphone'

# 3. Configuration pour les pointages
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ('teacher', 'date', 'time_in', 'time_out', 'location_in', 'location_out')
    list_filter = ('date', 'teacher')
    search_fields = ('teacher__user__username', 'teacher__user__first_name', 'teacher__user__last_name')
    date_hierarchy = 'date'
    
    fieldsets = (
        (None, {
            'fields': ('teacher', 'date')
        }),
        ('Arrivée', {
            'fields': ('time_in', 'location_in')
        }),
        ('Départ', {
            'fields': ('time_out', 'location_out')
        }),
    )

@admin.register(TeacherSchedule)
class TeacherScheduleAdmin(admin.ModelAdmin):
    list_display = ('teacher', 'date', 'is_scheduled')
    list_filter = ('date', 'is_scheduled')
    search_fields = ('teacher__user__username',)
    date_hierarchy = 'date'    

# 4. Désenregistrer le User original et réenregistrer avec notre version custom
admin.site.unregister(User)
admin.site.register(User, CustomUserAdmin)

# 5. Enregistrer le modèle Attendance
admin.site.register(Attendance, AttendanceAdmin)
