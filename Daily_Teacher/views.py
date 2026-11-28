from school_attendance.utils import debug_log, now_ist, safe_error  # batch 5
from django.forms import ValidationError
from django.shortcuts import get_object_or_404, render
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

from school_profile.filters import apply_filters
from school_class_teacher.models import teacherProfile
from school_profile.models import StaffTour, schoolDetails
from school_profile.serializers import schoolDetailsSerializer
from .models import LectureDescription, DailyTeacher
from .serializers import LectureDescriptionSerializer, DailyTeacherSerializer


class DailyTeacherCreateUpdate(APIView):
    def post(self, request):
        data = request.data.copy()
        debug_log("descss",data)
        lec_data = data.pop('lec_descriptions', [])

        dt_id = data.get('id')
        if dt_id:
            try:
                daily_teacher = DailyTeacher.objects.get(id=dt_id, is_active=True)
                serializer = DailyTeacherSerializer(daily_teacher, data=data, partial=True)
            except DailyTeacher.DoesNotExist:
                return Response({
                    'status': False,
                    'msg': 'DailyTeacher not found'
                }, status=status.HTTP_404_NOT_FOUND)
        else:
            serializer = DailyTeacherSerializer(data=data)

        if serializer.is_valid():
            saved_daily_teacher = serializer.save()

            linked_lectures = []
            for lec in lec_data:
                lec_id = lec.get('id', 0)

                if lec_id and lec_id != 0:
                    try:
                        lec_instance = LectureDescription.objects.get(id=lec_id, is_active=True)
                        lec_serializer = LectureDescriptionSerializer(lec_instance, data=lec, partial=True)
                    except LectureDescription.DoesNotExist:
                        continue  # Skip invalid IDs
                else:
                    lec_serializer = LectureDescriptionSerializer(data=lec)

                if lec_serializer.is_valid():
                    lec_instance = lec_serializer.save()
                    linked_lectures.append(lec_instance.id)
                else:
                    return Response({
                        'status': False,
                        'msg': 'Invalid lecture entry',
                        'error': lec_serializer.errors
                    }, status=status.HTTP_400_BAD_REQUEST)

            saved_daily_teacher.lec_descriptions.set(linked_lectures)

            return Response({
                'status': True,
                'msg': 'Saved successfully',
                'data': DailyTeacherSerializer(saved_daily_teacher).data
            }, status=status.HTTP_200_OK)

        return Response({
            'status': False,
            'msg': 'Validation failed',
            'error': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)


class DailyTeacherDetail(APIView):
    def post(self, request):
        dt_id = request.data.get('id')
        try:
            instance = DailyTeacher.objects.get(id=dt_id, is_active=True)
            serializer = DailyTeacherSerializer(instance)
            return Response({
                'status': True,
                'msg': 'Record fetched successfully',
                'data': serializer.data
            })
        except DailyTeacher.DoesNotExist:
            return Response({
                'status': False,
                'msg': 'DailyTeacher not found'
            }, status=status.HTTP_404_NOT_FOUND)



class DailyTeacherretrievebydate(APIView):
    def post(self, request):
        date = request.data.get('date')
        teacher_id = request.data.get('teacher_id')
        try:
            instance = DailyTeacher.objects.get(teacher_id=teacher_id,date=date, is_active=True)
            serializer = DailyTeacherSerializer(instance)
            return Response({
                'status': True,
                'msg': 'Record fetched by date and teacher successfully',
                'data': serializer.data
            })
        except DailyTeacher.DoesNotExist:
            return Response({
                'status': False,
                'msg': 'DailyTeacher not found'
            }, status=status.HTTP_404_NOT_FOUND)

from django.shortcuts import render
from django.http import HttpResponse
from django.template.loader import render_to_string
from .models import DailyTeacher
from .serializers import DailyTeacherSerializer

# class DailyTeacherRetrieveByDateReport(APIView):
#     def post(self, request):
#         date = request.data.get('date')
#         teacher_id = request.data.get('teacher_id')

#         school = get_object_or_404(schoolDetails, flag=True, is_active=True)
#         school_serializer = schoolDetailsSerializer(school, context={'request': request})
#         company_logo_url = school_serializer.data['school_logo'] if school and school_serializer and 'school_logo' in school_serializer.data else None
#         try:
#             # Fetch the DailyTeacher instance based on teacher_id and date
#             instance = DailyTeacher.objects.get(teacher_id=teacher_id, date=date, is_active=True)
#             # Serialize the instance to get the data
#             serializer = DailyTeacherSerializer(instance)
#             # Prepare the context for rendering the HTML template
#             context = {
#                 'status': True,
#                 'msg': 'Record fetched by date and teacher successfully',
#                 'data': serializer.data,
#                 'school_logo':company_logo_url,
#             }
#             # Render the HTML response using the 'teacher_detail.html' template
#             html_content = render_to_string('teacher_detail.html', context)
#             return HttpResponse(html_content)
#         except DailyTeacher.DoesNotExist:
#             return Response({
#                 'status': False,
#                 'msg': 'DailyTeacher not found'
#             }, status=status.HTTP_404_NOT_FOUND)

from django.http import HttpResponse
from django.template.loader import render_to_string
from weasyprint import HTML, CSS
from datetime import datetime
import os
from django.conf import settings
# English to Marathi month mapping
MARATHI_MONTHS = {
    'January': 'जानेवारी',
    'February': 'फेब्रुवारी',
    'March': 'मार्च',
    'April': 'एप्रिल',
    'May': 'मे',
    'June': 'जून',
    'July': 'जुलै',
    'August': 'ऑगस्ट',
    'September': 'सप्टेंबर',
    'October': 'ऑक्टोबर',
    'November': 'नोव्हेंबर',
    'December': 'डिसेंबर'
}

# English to Marathi day mapping
MARATHI_DAYS = {
    'Monday': 'सोमवार',
    'Tuesday': 'मंगळवार',
    'Wednesday': 'बुधवार',
    'Thursday': 'गुरुवार',
    'Friday': 'शुक्रवार',
    'Saturday': 'शनिवार',
    'Sunday': 'रविवार'
}

ENGLISH_TO_MARATHI_DIGITS = {
    '0': '०',
    '1': '१',
    '2': '२',
    '3': '३',
    '4': '४',
    '5': '५',
    '6': '६',
    '7': '७',
    '8': '८',
    '9': '९',
}
ENGLISH_TO_MARATHI_INITIALS = {
    'A': 'ए',  'B': 'बी', 'C': 'सी', 'D': 'डी', 'E': 'ई',
    'F': 'एफ', 'G': 'जी', 'H': 'एच', 'I': 'आय', 'J': 'जे',
    'K': 'के', 'L': 'एल', 'M': 'एम', 'N': 'एन', 'O': 'ओ',
    'P': 'पी', 'Q': 'क्यू', 'R': 'आर', 'S': 'एस', 'T': 'टी',
    'U': 'यू', 'V': 'व्ही', 'W': 'डब्ल्यू', 'X': 'एक्स', 'Y': 'वाय', 'Z': 'झेड',
}


class DailyTeacherRetrieveByDateReport(APIView):
    def post(self, request):
        date = request.data.get('date')
        teacher_id = request.data.get('teacher_id')

        if not date or not teacher_id:
            return Response({
                'status': False,
                'msg': 'Both date and teacher_id are required.'
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            instance = DailyTeacher.objects.filter(teacher_id=teacher_id, date=date, is_active=True).first()
        except DailyTeacher.DoesNotExist:
            return Response({
                'status': False,
                'msg': 'DailyTeacher not found'
            }, status=status.HTTP_404_NOT_FOUND)

        school = get_object_or_404(schoolDetails, id=instance.school_id, flag=True, is_active=True)
        school_serializer = schoolDetailsSerializer(school, context={'request': request})
        company_logo_url = school_serializer.data.get('school_logo', None)

        serializer = DailyTeacherSerializer(instance)

        # for date and month retrieve and convert in marathi
        daily_date = serializer.data.get('date')
        try:
            parsed_date = datetime.strptime(daily_date, "%Y-%m-%d")
            today_date = parsed_date.strftime('%d-%m-%Y')     # e.g., 19-04-2025
            month_en = parsed_date.strftime('%B')             # English month
            day_en = parsed_date.strftime('%A')               # English day
            
            month = MARATHI_MONTHS.get(month_en, month_en)
            day_name = MARATHI_DAYS.get(day_en, day_en)
            today_date_marathi = convert_to_marathi_numerals(today_date)

        except Exception as e:
            return Response({
                'status': False,
                'msg': 'Invalid date format in data',
                'error': safe_error(e)
            }, status=status.HTTP_400_BAD_REQUEST)
        
        teacher = serializer.data.get('teacher')
        try:
            teacher_data = get_object_or_404(teacherProfile, id=instance.school_id, flag=True, is_active=True)
            last_name = teacher_data.last_name
            first_initial = teacher_data.first_name[0] if teacher_data.first_name else ''
            middle_initial = teacher_data.middel_name[0] if teacher_data.middel_name else ''

            teacher_name = f"{last_name} {first_initial}. {middle_initial}."
            debug_log("teacher_data",teacher_name)
        except Exception as e:
            return Response({
                'status': False,
                'msg': 'Invalid teacher in pdf',
                'error': safe_error(e)
            }, status=status.HTTP_400_BAD_REQUEST)
        
        debug_log("teacher",teacher)
        # teacher_name=
        # Prepare context
        context = {
            'status': True,
            'msg': 'Record fetched by date and teacher successfully',
            'data': serializer.data,
            'school_logo': company_logo_url,
            'month':month,
            'day_name':day_name,
            'date':today_date_marathi,
            'teacher_name':teacher_name,
            'generated_date': now_ist().strftime('%d-%m-%Y'),
            'generated_time': now_ist().strftime('%I:%M %p'),
        }

        # Render the HTML template
        html_string = render_to_string('teacher_detail.html', context)

        # Path to custom font
        font_path = os.path.join(settings.BASE_DIR, 'static', 'fonts', 'mangal.ttf')

        # Define custom CSS for the PDF
        css = CSS(string=f"""
            @font-face {{
                font-family: 'Mangal';
                src: url('file://{font_path}');
            }}
            body {{
                font-family: 'Mangal', sans-serif;
                font-size: 12px;
            }}
            table {{
                width: 100%;
                border-collapse: collapse;
                margin-top: 20px;
            }}
            th, td {{
                border: 1px solid #000;
                padding: 8px;
                text-align: left;
            }}
            th {{
                background-color: #f2f2f2;
            }}
        """)

        # Generate the PDF
        pdf = HTML(string=html_string).write_pdf(stylesheets=[css])

        # Prepare the PDF response
        response = HttpResponse(pdf, content_type='application/pdf')
        response['Content-Disposition'] = f'inline; filename=teacher_report_{date}.pdf'
        return response

def convert_to_marathi_numerals(date_str):
        return ''.join(ENGLISH_TO_MARATHI_DIGITS.get(ch, ch) for ch in date_str)



class DailyTeacherBySchool(APIView):
    def post(self, request):
        school_id = request.data.get('school_id')
        teacher_id=request.data.get('teacher_id')
        if not school_id:
            return Response({
                'status': False,
                'msg': 'Missing school_id in request'
            }, status=status.HTTP_400_BAD_REQUEST)

        queryset = DailyTeacher.objects.filter(school_id=school_id,teacher_id=teacher_id,is_active=True).order_by('-date')
        serializer = DailyTeacherSerializer(queryset, many=True)
        return Response({
            'status': True,
            'msg': 'Records fetched successfully',
            'data': serializer.data
        })


class DailyTeacherDelete(APIView):
    def post(self, request):
        dt_id = request.data.get('id')
        try:
            instance = DailyTeacher.objects.get(id=dt_id)
            instance.is_active = False
            instance.save()
            return Response({
                'status': True,
                'msg': 'Deleted successfully'
            })
        except DailyTeacher.DoesNotExist:
            return Response({
                'status': False,
                'msg': 'DailyTeacher not found'
            }, status=status.HTTP_404_NOT_FOUND)





class DailyTeacherFilterView(APIView): 
    def post(self, request, *args, **kwargs):
        try:
            # Extract filters from the request body
            filters = request.data.get("filters", {})
            debug_log("Applied Filters:", filters)
            

            if not isinstance(filters, dict):
                raise ValidationError("Filters must be a dictionary.")

            # Apply dynamic filters
            queryset = apply_filters(DailyTeacher, filters)
            debug_log("Result Count:", queryset.count())

            # Serialize the filtered data
            serializer = DailyTeacherSerializer(queryset, many=True)
            return Response({"success": True, "data": serializer.data}, status=200)

        except Exception as e:
            return Response({"success": False, "error": safe_error(e)}, status=400)

