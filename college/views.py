from django.shortcuts import render

# Create your views here.

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import get_object_or_404
from .models import Department
from .serializers import DepartmentSerializer


class DepartmentCreateAPIView(APIView):
    def post(self, request):
        school_id = request.data.get('school')
        if not school_id:
            return Response({'error': 'school field is required'}, status=status.HTTP_400_BAD_REQUEST)
        
        serializer = DepartmentSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({'message': 'Department created successfully', 'data': serializer.data}, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class DepartmentUpdateAPIView(APIView):
    def post(self, request, pk):
        school_id = request.data.get('school')
        if not school_id:
            return Response({'error': 'school field is required'}, status=status.HTTP_400_BAD_REQUEST)
        
        department = get_object_or_404(Department, pk=pk, school_id=school_id)
        serializer = DepartmentSerializer(department, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response({'message': 'Department updated successfully', 'data': serializer.data})
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class DepartmentRetrieveAPIView(APIView):
    def post(self, request, pk):
        school_id = request.data.get('school')
        if not school_id:
            return Response({'error': 'school field is required'}, status=status.HTTP_400_BAD_REQUEST)

        department = get_object_or_404(Department, pk=pk, school_id=school_id)
        serializer = DepartmentSerializer(department)
        return Response(serializer.data)


class DepartmentListAPIView(APIView):
    def post(self, request):
        school_id = request.data.get('school')
        if not school_id:
            return Response({'error': 'school field is required'}, status=status.HTTP_400_BAD_REQUEST)

        departments = Department.objects.filter(school_id=school_id)
        serializer = DepartmentSerializer(departments, many=True)
        return Response(serializer.data)

