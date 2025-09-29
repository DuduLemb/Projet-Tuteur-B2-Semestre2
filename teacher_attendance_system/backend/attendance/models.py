from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone


class TeacherSchedule(models.Model):
    teacher = models.ForeignKey('Teacher', on_delete=models.CASCADE)
    date = models.DateField()
    is_scheduled = models.BooleanField(default=True)
    
    class Meta:
        unique_together = ('teacher', 'date')
        verbose_name = "Programmation enseignant"
        verbose_name_plural = "Programmations enseignants"

    @classmethod
    def is_teacher_scheduled(cls, teacher, date):
        """Vérifie si un enseignant est programmé à une date donnée"""
        try:
            schedule = cls.objects.get(teacher=teacher, date=date)
            return schedule.is_scheduled
        except cls.DoesNotExist:
            return False




class Teacher(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    phone = models.CharField(max_length=15, blank=True, null=True)
    
    def __str__(self):
        return self.user.username

class Attendance(models.Model):
    teacher = models.ForeignKey(Teacher, on_delete=models.CASCADE)
    date = models.DateField(default=timezone.now)
    time_in = models.DateTimeField(null=True, blank=True)
    time_out = models.DateTimeField(null=True, blank=True)
    location_in = models.CharField(max_length=100, blank=True)
    location_out = models.CharField(max_length=100, blank=True)

    
    class Meta:
        unique_together = ('teacher', 'date')
    
    def __str__(self):
        return f"{self.teacher.user.username} - {self.date}"
