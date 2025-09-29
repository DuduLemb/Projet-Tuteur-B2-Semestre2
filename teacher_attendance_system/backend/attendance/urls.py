from django.urls import path
from .views import LoginView, AttendanceView, ReportView, LogoutView, ScheduleCheckView

urlpatterns = [
    path('login/', LoginView.as_view(), name='login'),
    path('attendance/', AttendanceView.as_view(), name='attendance'),
    path('reports/<str:report_type>/', ReportView.as_view(), name='reports'),
    path('logout/', LogoutView.as_view(), name='logout'),
    path('schedule/check/', ScheduleCheckView.as_view(), name='schedule-check'),
]