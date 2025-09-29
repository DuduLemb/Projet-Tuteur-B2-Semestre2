from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from django.http import HttpResponse
from reportlab.lib.pagesizes import letter, landscape
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors
from reportlab.lib.units import inch
from io import BytesIO
from datetime import date, timedelta, datetime
from django.db.models import Q
from .models import Teacher, Attendance, TeacherSchedule
from .utils import is_valid_location
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth import authenticate


class LoginView(APIView):
    def post(self, request):
        username = request.data.get('username')
        password = request.data.get('password')
        user = authenticate(username=username, password=password)
        
        if user:
            Teacher.objects.get_or_create(user=user)
            refresh = RefreshToken.for_user(user)
            return Response({
                'access': str(refresh.access_token),
                'refresh': str(refresh)
            })
        return Response({'error': 'Invalid credentials'}, status=status.HTTP_401_UNAUTHORIZED)


class AttendanceView(APIView):
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        teacher = request.user.teacher
        action = request.data.get('action')
        location = request.data.get('location')
        today = date.today()
        
        # Vérification programmation
        if not TeacherSchedule.is_teacher_scheduled(teacher, today):
            return Response(
                {"error": "Vous n'êtes pas programmé aujourd'hui"},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Vérification géolocalisation
        lat, lon = map(float, location.split(','))
        if not is_valid_location(lat, lon):
            return Response(
                {"error": "Vous devez être dans l'établissement pour pointer"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if action == 'in':
            if Attendance.objects.filter(teacher=teacher, date=today).exists():
                return Response({'error': 'Already checked in today'}, status=status.HTTP_400_BAD_REQUEST)
            
            Attendance.objects.create(
                teacher=teacher,
                date=today,
                time_in=datetime.now(),
                location_in=location
            )
            return Response({'status': 'Check-in recorded'})
        
        elif action == 'out':
            attendance = Attendance.objects.filter(teacher=teacher, date=today).first()
            if not attendance:
                return Response({'error': 'Check-in required first'}, status=status.HTTP_400_BAD_REQUEST)
            
            attendance.time_out = datetime.now()
            attendance.location_out = location
            attendance.save()
            return Response({'status': 'Check-out recorded'})
        
        return Response({'error': 'Invalid action'}, status=status.HTTP_400_BAD_REQUEST)


class ReportView(APIView):
    permission_classes = [IsAuthenticated]
    
    def get(self, request, report_type):
        if report_type == 'daily':
            report_date = request.GET.get('date')
            return self.generate_daily_pdf(report_date)
        elif report_type == 'weekly':
            start_date = request.GET.get('start_date')
            end_date = request.GET.get('end_date')
            return self.generate_weekly_pdf(start_date, end_date)
        return Response({'error': 'Invalid report type'}, status=status.HTTP_400_BAD_REQUEST)
    
    def generate_daily_pdf(self, report_date):
        try:
            target_date = date.fromisoformat(report_date)
        except (TypeError, ValueError):
            return Response({'error': 'Format de date invalide'}, status=status.HTTP_400_BAD_REQUEST)

        buffer = BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=letter,
            leftMargin=0.5*inch,
            rightMargin=0.5*inch
        )
        elements = []
        styles = getSampleStyleSheet()
        
        # En-tête
        elements.append(Paragraph(
            f"Rapport Journalier - {target_date.strftime('%A %d %B %Y')}",
            styles['Title']
        ))
        elements.append(Spacer(1, 0.2*inch))
        
        # Récupération des données
        scheduled_teachers = TeacherSchedule.objects.filter(
            date=target_date,
            is_scheduled=True
        ).select_related('teacher__user')
        
        attendances = Attendance.objects.filter(
            date=target_date,
            teacher__in=[st.teacher for st in scheduled_teachers]
        ).select_related('teacher__user')
        
        # Préparation des données
        data = [
            [
                Paragraph('<b>Enseignant</b>', styles['Normal']),
                Paragraph('<b>Statut</b>', styles['Normal']),
                Paragraph('<b>Arrivée</b>', styles['Normal']),
                Paragraph('<b>Départ</b>', styles['Normal']),
                Paragraph('<b>Localisation</b>', styles['Normal'])
            ]
        ]
        
        attendance_dict = {att.teacher_id: att for att in attendances}
        
        # Liste pour stocker les indices des lignes avec "Absent"
        absent_rows = []
        
        for i, schedule in enumerate(scheduled_teachers, start=1):
            teacher = schedule.teacher
            att = attendance_dict.get(teacher.id)
            
            teacher_name = teacher.user.get_full_name() or teacher.user.username
            
            if att:
                status_text = "Présent"
                arrival_time = att.time_in.strftime('%H:%M') if att.time_in else '-'
                departure_time = att.time_out.strftime('%H:%M') if att.time_out else '-'
                location = att.location_in if att.location_in else '-'
            else:
                status_text = "Absent"
                arrival_time = "-"
                departure_time = "-"
                location = "-"
                absent_rows.append(i)  # Stocker l'indice de la ligne
            
            data.append([
                Paragraph(teacher_name, styles['Normal']),
                status_text,
                arrival_time,
                departure_time,
                location
            ])
        
        # Configuration du tableau
        col_widths = [2.0*inch, 0.8*inch, 0.8*inch, 0.8*inch, 1.5*inch]
        table = Table(data, colWidths=col_widths, repeatRows=1)
        
        # Style de base
        style = TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#3f51b5')),
            ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
            ('ALIGN', (0,0), (-1,-1), 'CENTER'),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
            ('FONTSIZE', (0,0), (-1,0), 10),
            ('BOTTOMPADDING', (0,0), (-1,0), 12),
            ('BACKGROUND', (0,1), (-1,-1), colors.HexColor('#f8f9fa')),
            ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#dddddd')),
            ('ALIGN', (0,0), (0,-1), 'LEFT'),
            ('LEFTPADDING', (0,0), (0,-1), 8),
        ])
        
        # Ajout des styles conditionnels pour les absents
        for row in absent_rows:
            style.add('TEXTCOLOR', (1,row), (1,row), colors.red)  # Colonne Statut seulement
        
        table.setStyle(style)
        elements.append(table)
        elements.append(Spacer(1, 0.3*inch))
        
        # Statistiques
        present_count = len(attendance_dict)
        total_count = len(scheduled_teachers)
        if total_count > 0:
            presence_rate = (present_count / total_count) * 100
            rate_text = f"{presence_rate:.1f}%"
        else:
            rate_text = "N/A (aucun enseignant programmé)"

        elements.append(Paragraph(
            f"<b>Taux de présence :</b> {present_count}/{total_count} enseignants ({rate_text})",
            styles['BodyText']
        ))
        
        doc.build(elements)
        buffer.seek(0)
        
        response = HttpResponse(buffer, content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="rapport_journalier_{target_date}.pdf"'
        return response
    
    def generate_weekly_pdf(self, start_date, end_date):
        try:
            start = date.fromisoformat(start_date)
            end = date.fromisoformat(end_date)
        except (TypeError, ValueError):
            return Response({'error': 'Format de date invalide'}, status=status.HTTP_400_BAD_REQUEST)

        buffer = BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=landscape(letter),
            leftMargin=0.5*inch,
            rightMargin=0.5*inch
        )
        elements = []
        styles = getSampleStyleSheet()
        
        # En-tête
        elements.append(Paragraph(
            f"Rapport Hebdomadaire du {start.strftime('%d/%m/%Y')} au {end.strftime('%d/%m/%Y')}",
            styles['Title']
        ))
        elements.append(Spacer(1, 0.2*inch))
        
        # Récupération des données
        dates = [start + timedelta(days=i) for i in range((end - start).days + 1)]
        
        # Enseignants programmés au moins un jour
        scheduled_teachers = TeacherSchedule.objects.filter(
            date__range=[start, end],
            is_scheduled=True
        ).values('teacher').distinct()
        
        teacher_ids = [st['teacher'] for st in scheduled_teachers]
        teachers = Teacher.objects.filter(id__in=teacher_ids).select_related('user')
        
        # Récupération des pointages en une seule requête
        attendances = Attendance.objects.filter(
            date__range=[start, end],
            teacher_id__in=teacher_ids
        ).select_related('teacher__user')
        
        # Préparation des données
        headers = ['Enseignant'] + [d.strftime('%a\n%d/%m') for d in dates]
        data = [headers]
        
        # Pré-calcul des programmations
        schedule_map = {
            (sc.teacher_id, sc.date): sc 
            for sc in TeacherSchedule.objects.filter(
                teacher_id__in=teacher_ids,
                date__range=[start, end]
            )
        }
        
        # Pré-calcul des présences
        attendance_map = {
            (att.teacher_id, att.date): att 
            for att in attendances
        }
        
        for teacher in teachers:
            row = [Paragraph(teacher.user.get_full_name() or teacher.user.username, styles['Normal'])]
            
            for day in dates:
                # Vérifier si programmé ce jour
                scheduled = schedule_map.get((teacher.id, day))
                
                if not scheduled:
                    row.append('N/A')
                else:
                    # Vérifier présence
                    if attendance_map.get((teacher.id, day)):
                        row.append('✓')
                    else:
                        row.append('✗')
            
            data.append(row)
        
        # Configuration du tableau
        first_col_width = 2.0 * inch
        day_col_width = 0.5 * inch
        col_widths = [first_col_width] + [day_col_width] * len(dates)
        
        table = Table(data, colWidths=col_widths, repeatRows=1)
        
        # Style conditionnel pour les symboles
        symbol_styles = []
        for r in range(1, len(data)):
            for c in range(1, len(data[0])):
                cell_value = data[r][c]
                if cell_value == '✓':
                    symbol_styles.append(('TEXTCOLOR', (c,r), (c,r), colors.green))
                elif cell_value == '✗':
                    symbol_styles.append(('TEXTCOLOR', (c,r), (c,r), colors.red))
                elif cell_value == 'N/A':
                    symbol_styles.append(('TEXTCOLOR', (c,r), (c,r), colors.grey))
        
        table.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#3f51b5')),
            ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
            ('ALIGN', (0,0), (-1,-1), 'CENTER'),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
            ('FONTSIZE', (0,0), (-1,0), 8),
            ('FONTSIZE', (0,1), (-1,-1), 9),
            ('BACKGROUND', (0,1), (-1,-1), colors.HexColor('#f8f9fa')),
            ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#dddddd')),
            ('ALIGN', (0,0), (0,-1), 'LEFT'),
            ('LEFTPADDING', (0,0), (0,-1), 8),
        ] + symbol_styles))
        
        elements.append(table)
        elements.append(Spacer(1, 0.3*inch))
        
        # Légende
        legend = [
            Paragraph("<b>Légende:</b>", styles['Normal']),
            Paragraph("✓ : Programmé et a pointé", styles['Normal']),
            Paragraph("✗ : Programmé mais n'a pas pointé", styles['Normal']),
            Paragraph("N/A : Non programmé ce jour", styles['Normal'])
        ]
        
        for item in legend:
            elements.append(item)
        
        # Statistiques
        total_days = len(dates)
        total_teachers = len(teachers)
        elements.append(Spacer(1, 0.2*inch))
        elements.append(Paragraph(
            f"<b>Période :</b> {total_days} jours | <b>Enseignants :</b> {total_teachers}",
            styles['BodyText']
        ))
        
        doc.build(elements)
        buffer.seek(0)
        
        response = HttpResponse(buffer, content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="rapport_hebdomadaire_{start}_{end}.pdf"'
        return response


class ScheduleCheckView(APIView):
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        teacher = request.user.teacher
        date_param = request.GET.get('date', date.today().isoformat())
        
        try:
            target_date = date.fromisoformat(date_param)
        except ValueError:
            return Response({"error": "Format de date invalide"}, status=400)
        
        is_scheduled = TeacherSchedule.is_teacher_scheduled(teacher, target_date)
        
        return Response({
            "date": target_date.isoformat(),
            "is_scheduled": is_scheduled,
            "teacher": teacher.user.username
        })


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        return Response({'status': 'Successfully logged out'})