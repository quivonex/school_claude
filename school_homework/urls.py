from django.urls import path
from . import views

urlpatterns = [
    path('subject_create/',views.CreateSubjectAPIView.as_view(), name='teacher_create'),
    path('subject_retrieve/',views.RetrieveSubjectAPIView.as_view(), name='teacher_retrieve'),
    path('subject_update/',views.UpdateSubjectAPIView.as_view(), name='teacher_update'),
    path('subject_delete/',views.SoftDeleteSubjectAPIView.as_view(), name='teacher_delete'),
    path('subject_retrieveAll/',views.RetrieveSubjectsBySchoolAPIView.as_view(), name='teacher_retrieveAll'),
    path('subject_filter/',views.SubjectFilterView.as_view()),

    # 

    # path('timetable_create/',views.BulkCreateTeacherTimetableView.as_view(), name='timetable_create'),
    # path('timetable_retrieveAll/',views.TeacherTimetableRetrieveAllView.as_view(), name='timetable_retrieveAll'),
    # path('timetable_retrieve_by_class/',views.TeacherTimetableRetrieveByClassroomView.as_view(), name='timetable_retrieveAll'),
    # path('timetable_retrieve_by_teacher/',views.TeacherTimetableRetrieveByTeacherView.as_view(), name='timetable_retrieveAll'),
    # path('timetable_retrieve/',views.TeacherTimetableRetrieveView.as_view(), name='timetable_retrieve'),
    # path('timetable_update/',views.TeacherTimetableUpdateView.as_view(), name='timetable_update'),
    # path('timetable_filter/',views.TeacherTimetableFilterView.as_view()),
# TeacherTimetableFilterView

    path('homework_create/',views.CreateHomeworkView.as_view(), name='homework_create'),
    path('homework_retrieveAll/',views.RetrieveAllHomeworkView.as_view(), name='homework_retrieveAll'),
    path('homework_retrieve_id/',views.RetrieveHomeworkView.as_view(), name='homework_retrieve'),
    path('homework_retrieve_classroom_id/',views.RetrieveHomeworkByClassroomView.as_view(), name='homework_retrieve'),
    path('homework_retrieve_teacher_id/',views.RetrieveHomeworkByTeacherView.as_view(), name='homework_retrieve'),
    path('homework_update/',views.UpdateHomeworkView.as_view(), name='homework_update'),
    path('homework_filter/',views.SchoolhomeworkFilterView.as_view()),

# SchoolhomeworkFilterView

    path('teacher-subject/create/',views.TeacherSubjectCreateView.as_view(), name='TeacherSubject-create/'),
    path('teacher-subject/all/', views.RetrieveAllTeacherSubjectDetailsView.as_view(), name='teacher-subject-details-all'),
    path('teacher-subject/retrieve/',views.RetrieveTeacherSubjectDetailsView.as_view(), name='teacher-subject-details-get'),
    path('teacher-subject/retrieve_class/',views.TeacherSubjectClassView.as_view()),
    path('teacher-subject/update/',views.UpdateTeacherSubjectDetailsView.as_view(), name='teacher-subject-details-update'),


# 
    path('timetable/create/', views.CreateTimetableEntryView.as_view(), name='timetable-create'),
    path('timetable/update/', views.UpdateTimetableEntryView.as_view(), name='timetable-update'),
    path('timetable/retrive/', views.RetrieveTimetableEntryView.as_view(), name='timetable-get'),
    path('timetable/retrive_id/', views.RetrieveTimetableIdView.as_view(), name='timetable-id'),
    path('timetable/retrive_teacher/', views.TimetableByTeacherView.as_view()),
    path('timetable/list/', views.ListTimetableEntriesView.as_view(), name='timetable-list'),
    path('timetable/list/App/', views.ListTimetableEntriesViewApp.as_view(), name='timetable-list'),


# 


]