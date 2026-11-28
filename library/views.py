from school_attendance.utils import debug_log, safe_error  # batch 5
from django.forms import ValidationError
from django.shortcuts import render

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

from school_profile.filters import apply_filters
from school_profile.models import schoolDetails
from school_class_teacher.models import teacherProfile
from student_profile.models import StudentProfile
from .models import Category
from .serializers import CategorySerializer


class CreateCategoryView(APIView):
    def post(self, request):
        serializer = CategorySerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({'message': 'Category created successfully', 'data': serializer.data}, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class UpdateCategoryView(APIView):
    def post(self, request):
        category_id = request.data.get('id')
        try:
            category = Category.objects.get(id=category_id, is_active=True)
        except Category.DoesNotExist:
            return Response({'error': 'Category not found'}, status=status.HTTP_404_NOT_FOUND)

        serializer = CategorySerializer(category, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response({'message': 'Category updated successfully', 'data': serializer.data})
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class GetCategoryByIdView(APIView):
    def post(self, request):
        category_id = request.data.get('id')
        try:
            category = Category.objects.get(id=category_id, is_active=True)
            serializer = CategorySerializer(category)
            return Response({'data': serializer.data})
        except Category.DoesNotExist:
            return Response({'error': 'Category not found'}, status=status.HTTP_404_NOT_FOUND)


class GetCategoriesBySchoolView(APIView):
    def post(self, request):
        school_id = request.data.get('school_id')
        categories = Category.objects.filter(school_id=school_id, is_active=True)
        serializer = CategorySerializer(categories, many=True)
        return Response({'data': serializer.data})


class SoftDeleteCategoryView(APIView):
    def post(self, request):
        category_id = request.data.get('id')
        try:
            category = Category.objects.get(id=category_id, is_active=True)
            category.is_active = False
            category.save()
            return Response({'message': 'Category soft deleted'})
        except Category.DoesNotExist:
            return Response({'error': 'Category not found'}, status=status.HTTP_404_NOT_FOUND)




# ////////////////////////////////////////////////////////////////////////////////////////////////////////////////


from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import Book,  Category, SubjectMaster
from .serializers import BookSerializer


class CreateBookView(APIView):
    def post(self, request):
        data = request.data

        # Validate foreign keys
        school = schoolDetails.objects.filter(id=data.get('school')).first()
        if not school:
            return Response({'error': 'Invalid school ID'}, status=status.HTTP_400_BAD_REQUEST)

        category = Category.objects.filter(id=data.get('category')).first()
        if not category:
            return Response({'error': 'Invalid category ID'}, status=status.HTTP_400_BAD_REQUEST)

        if (data.get('subject')):
            subject = SubjectMaster.objects.filter(id=data.get('subject')).first()
            if not subject:
                return Response({'error': 'Invalid subject ID'}, status=status.HTTP_400_BAD_REQUEST)

        serializer = BookSerializer(data=data)
        if serializer.is_valid():
            serializer.save()
            return Response({'message': 'Book created', 'data': serializer.data}, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class UpdateBookView(APIView):
    def post(self, request):
        book_id = request.data.get('id')
        try:
            book = Book.objects.get(id=book_id, is_active=True)
        except Book.DoesNotExist:
            return Response({'error': 'Book not found'}, status=status.HTTP_404_NOT_FOUND)

        # Foreign key validation (optional for update, only if values are passed)
        if 'school' in request.data:
            if not schoolDetails.objects.filter(id=request.data['school']).exists():
                return Response({'error': 'Invalid school ID'}, status=status.HTTP_400_BAD_REQUEST)
        if 'category' in request.data:
            if not Category.objects.filter(id=request.data['category']).exists():
                return Response({'error': 'Invalid category ID'}, status=status.HTTP_400_BAD_REQUEST)
        if 'subject' in request.data:
            if not SubjectMaster.objects.filter(id=request.data['subject']).exists():
                return Response({'error': 'Invalid subject ID'}, status=status.HTTP_400_BAD_REQUEST)

        serializer = BookSerializer(book, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response({'message': 'Book updated', 'data': serializer.data})
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class GetBookByIdView(APIView):
    def post(self, request):
        book_id = request.data.get('id')
        try:
            book = Book.objects.get(id=book_id, is_active=True)
            serializer = BookSerializer(book)
            return Response({'data': serializer.data})
        except Book.DoesNotExist:
            return Response({'error': 'Book not found'}, status=status.HTTP_404_NOT_FOUND)


class GetBooksBySchoolView(APIView):
    def post(self, request):
        school_id = request.data.get('school_id')
        if not schoolDetails.objects.filter(id=school_id).exists():
            return Response({'error': 'Invalid school ID'}, status=status.HTTP_400_BAD_REQUEST)

        books = Book.objects.filter(school_id=school_id, is_active=True)
        serializer = BookSerializer(books, many=True)
        return Response({'data': serializer.data})


class SoftDeleteBookView(APIView):
    def post(self, request):
        book_id = request.data.get('id')
        try:
            book = Book.objects.get(id=book_id, is_active=True)
            book.is_active = False
            book.save()
            return Response({'message': 'Book soft deleted'})
        except Book.DoesNotExist:
            return Response({'error': 'Book not found'}, status=status.HTTP_404_NOT_FOUND)



class BookFilterView(APIView): 
    def post(self, request, *args, **kwargs):
        try:
            # Extract filters from the request body
            filters = request.data.get("filters", {})
            debug_log("Applied Filters:", filters)
            

            if not isinstance(filters, dict):
                raise ValidationError("Filters must be a dictionary.")

            # Apply dynamic filters
            queryset = apply_filters(Book, filters)
            debug_log("Result Count:", queryset.count())

            # Serialize the filtered data
            serializer = BookSerializer(queryset, many=True)
            return Response({"success": True, "data": serializer.data}, status=200)

        except Exception as e:
            return Response({"success": False, "error": safe_error(e)}, status=400)




# //////////////////////////////////////////////////////////////////////////////////////////////////////////////

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import Issue,  Book
from .serializers import IssueSerializer


class CreateIssueView(APIView):
    def post(self, request):
        data = request.data

        debug_log("issue",data)
       

        # Validate foreign keys
        if not schoolDetails.objects.filter(id=data.get('school')).exists():
            return Response({'error': 'Invalid school ID'}, status=status.HTTP_400_BAD_REQUEST)
        # book_id = int(data.get('book')) if data.get('book') else None
        # if not book_id or not Book.objects.filter(id=book_id).exists():
        #     return Response({'error': 'Invalid book ID'}, status=status.HTTP_400_BAD_REQUEST)

        # book = Book.objects.get(id=book_id)
        book_ids = data.get('books', [])
        if not isinstance(book_ids, list) or not all(Book.objects.filter(id=bid).exists() for bid in book_ids):
            return Response({'error': 'Invalid book IDs'}, status=status.HTTP_400_BAD_REQUEST)
        member_type = data.get('member_type')
        if member_type == 'student':
            if not StudentProfile.objects.filter(id=data.get('student')).exists():
                return Response({'error': 'Invalid student ID'}, status=status.HTTP_400_BAD_REQUEST)
        elif member_type == 'teacher':
            if not teacherProfile.objects.filter(id=data.get('teacher')).exists():
                return Response({'error': 'Invalid teacher ID'}, status=status.HTTP_400_BAD_REQUEST)
        elif member_type == 'teacher':
            if not data.get('name'):
                return Response({'error': 'Invalid member_type. Must be "student" or "teacher"'}, status=status.HTTP_400_BAD_REQUEST)



        serializer = IssueSerializer(data=data)
        if serializer.is_valid():
            issue=serializer.save()

            for book in issue.books.all():
                book.available_copies -= 1
                book.save()
            return Response({'message': 'Issue created successfully', 'data': serializer.data}, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class UpdateIssueView(APIView):
    def post(self, request):
        issue_id = request.data.get('id')
        try:
            issue = Issue.objects.get(id=issue_id, is_active=True)
        except Issue.DoesNotExist:
            return Response({'error': 'Issue not found'}, status=status.HTTP_404_NOT_FOUND)

        serializer = IssueSerializer(issue, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response({'message': 'Issue updated', 'data': serializer.data})
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class GetIssueByIdView(APIView):
    def post(self, request):
        issue_id = request.data.get('id')
        try:
            issue = Issue.objects.get(id=issue_id, is_active=True)
            serializer = IssueSerializer(issue)
            return Response({'data': serializer.data})
        except Issue.DoesNotExist:
            return Response({'error': 'Issue not found'}, status=status.HTTP_404_NOT_FOUND)


class GetIssuesBySchoolView(APIView):
    def post(self, request):
        school_id = request.data.get('school_id')
        if not schoolDetails.objects.filter(id=school_id).exists():
            return Response({'error': 'Invalid school ID'}, status=status.HTTP_400_BAD_REQUEST)

        issues = Issue.objects.filter(school_id=school_id, is_active=True)
        serializer = IssueSerializer(issues, many=True)
        return Response({'data': serializer.data})


class SoftDeleteIssueView(APIView):
    def post(self, request):
        issue_id = request.data.get('id')
        try:
            issue = Issue.objects.get(id=issue_id, is_active=True)
            issue.is_active = False
            issue.save()
            return Response({'message': 'Issue soft deleted'})
        except Issue.DoesNotExist:
            return Response({'error': 'Issue not found'}, status=status.HTTP_404_NOT_FOUND)


class IssueFilterView(APIView): 
    def post(self, request, *args, **kwargs):
        try:
            # Extract filters from the request body
            filters = request.data.get("filters", {})
            debug_log("Applied Filters:", filters)
            

            if not isinstance(filters, dict):
                raise ValidationError("Filters must be a dictionary.")

            # Apply dynamic filters
            queryset = apply_filters(Issue, filters)
            debug_log("Result Count:", queryset.count())

            # Serialize the filtered data
            serializer = IssueSerializer(queryset, many=True)
            return Response({"success": True, "data": serializer.data}, status=200)

        except Exception as e:
            return Response({"success": False, "error": safe_error(e)}, status=400)

