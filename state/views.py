from rest_framework.permissions import AllowAny
from accounts.utils import OptionalJWTAuthentication
from django.shortcuts import render
from django.core.cache import cache
import requests
# Create your views here.
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import State,District,Taluka
from .serializers import StateSerializer,DistrictSerializer,TalukaSerializer
from django.shortcuts import get_object_or_404
from decimal import Decimal
from django.conf import settings
import hashlib
import re
from .models import LocationMaster
from .serializers import LocationMasterSerializer



def get_pincode_details(pin_code):

    cache_key = f"postal_pincode_{pin_code}"

    cached_data = cache.get(cache_key)

    if cached_data is not None:
        return cached_data

    url = f"https://api.postalpincode.in/pincode/{pin_code}"

    headers = {
        "User-Agent": "Mozilla/5.0",
        "Accept": "application/json"
    }

    response = requests.get(
        url,
        headers=headers,
        timeout=30
    )

    response.raise_for_status()

    result = response.json()

    if not result or result[0].get("Status") != "Success":
        return []

    post_offices = result[0].get("PostOffice") or []

    if post_offices:
        cache.set(
            cache_key,
            post_offices,
            timeout=86400
        )

    return post_offices

# CREATE
class StateCreateAPIView(APIView):
    def post(self, request):
        serializer = StateSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({
                'msg': 'State created successfully',
                'status': 'success',
                'data': serializer.data
            }, status=status.HTTP_201_CREATED)
        return Response({
            'msg': 'Validation failed',
            'status': 'error',
            'errors': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)


# UPDATE
class StateUpdateAPIView(APIView):
    def post(self, request):
        state_id = request.data.get('id')
        state_instance = get_object_or_404(State, id=state_id)
        
        serializer = StateSerializer(state_instance, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response({
                'msg': 'State updated successfully',
                'status': 'success',
                'data': serializer.data
            }, status=status.HTTP_200_OK)
        return Response({
            'msg': 'Validation failed',
            'status': 'error',
            'errors': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)


# RETRIEVE SINGLE
class StateRetrieveAPIView(APIView):
    # Public endpoint (no login needed) - see BATCH_2.md
    permission_classes = [AllowAny]
    authentication_classes = [OptionalJWTAuthentication]

    def post(self, request):
        state_id = request.data.get('id')
        state_instance = get_object_or_404(State, id=state_id)
        serializer = StateSerializer(state_instance)
        return Response({
            'msg': 'State fetched successfully',
            'status': 'success',
            'data': serializer.data
        }, status=status.HTTP_200_OK)


# RETRIEVE ALL
class StateListActiveAPIView(APIView):
    # Public endpoint (no login needed) - see BATCH_2.md
    permission_classes = [AllowAny]
    authentication_classes = [OptionalJWTAuthentication]

    def post(self, request):
        states = State.objects.filter(is_active=True,flag=True).order_by('state_name')
        serializer = StateSerializer(states, many=True)
        return Response({
            'msg': 'All states fetched successfully',
            'status': 'success',
            'data': serializer.data
        }, status=status.HTTP_200_OK)

# RETRIEVE ALL
class StateListAPIView(APIView):
    # Public endpoint (no login needed) - see BATCH_2.md
    permission_classes = [AllowAny]
    authentication_classes = [OptionalJWTAuthentication]

    def post(self, request):
        states = State.objects.filter(flag=True).order_by('state_name')
        serializer = StateSerializer(states, many=True)
        return Response({
            'msg': 'All states fetched successfully',
            'status': 'success',
            'data': serializer.data
        }, status=status.HTTP_200_OK)
    

# RETRIEVE SINGLE
class StateDeleteAPIView(APIView):
    def post(self, request):
        state_id = request.data.get('id')
        state_instance = get_object_or_404(State, id=state_id)
        state_instance.flag=False
        state_instance.save()
        # serializer = StateSerializer(state_instance)
        return Response({
            'msg': 'State Deleted successfully',
            'status': 'success',
            
        }, status=status.HTTP_200_OK)
    

# ////////////////////////////////////////////////////////////

from .models import State  # make sure this is imported

class DistrictCreateAPIView(APIView):
    def post(self, request):
        state_id = request.data.get('state')
        if not state_id:
            return Response({
                'msg': 'State ID is required',
                'status': 'error'
            }, status=status.HTTP_400_BAD_REQUEST)

        # Explicitly check if the state exists
        if not State.objects.filter(id=state_id, is_active=True, flag=True).exists():
            return Response({
                'msg': 'Invalid state ID or state is inactive',
                'status': 'error'
            }, status=status.HTTP_400_BAD_REQUEST)

        serializer = DistrictSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({
                'msg': 'District created successfully',
                'status': 'success',
                'data': serializer.data
            }, status=status.HTTP_201_CREATED)
        return Response({
            'msg': 'Validation failed',
            'status': 'error',
            'errors': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)



class DistrictUpdateAPIView(APIView):
    def post(self, request):
        district_id = request.data.get('id')
        if not district_id:
            return Response({
                'msg': 'District ID is required',
                'status': 'error'
            }, status=status.HTTP_400_BAD_REQUEST)

        district_instance = get_object_or_404(District, id=district_id)

        # Optional: Validate state ID if provided
        state_id = request.data.get('state')
        if state_id:  # Only validate if it's being updated
            if not State.objects.filter(id=state_id, is_active=True, flag=True).exists():
                return Response({
                    'msg': 'Invalid state ID or state is inactive',
                    'status': 'error'
                }, status=status.HTTP_400_BAD_REQUEST)

        serializer = DistrictSerializer(district_instance, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response({
                'msg': 'District updated successfully',
                'status': 'success',
                'data': serializer.data
            }, status=status.HTTP_200_OK)
        return Response({
            'msg': 'Validation failed',
            'status': 'error',
            'errors': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)



# ///


# RETRIEVE SINGLE
class DistrictRetrieveAPIView(APIView):
    # Public endpoint (no login needed) - see BATCH_2.md
    permission_classes = [AllowAny]
    authentication_classes = [OptionalJWTAuthentication]

    def post(self, request):
        district_id = request.data.get('id')
        district_instance = get_object_or_404(District, id=district_id)
        serializer = DistrictSerializer(district_instance)
        return Response({
            'msg': 'District fetched successfully',
            'status': 'success',
            'data': serializer.data
        }, status=status.HTTP_200_OK)


# RETRIEVE ALL
class DistrictListActiveAPIView(APIView):
    # Public endpoint (no login needed) - see BATCH_2.md
    permission_classes = [AllowAny]
    authentication_classes = [OptionalJWTAuthentication]

    def post(self, request):
        districts = District.objects.filter(is_active=True, flag=True).order_by('district_name')
        serializer = DistrictSerializer(districts, many=True)
        return Response({
            'msg': 'All districts fetched successfully',
            'status': 'success',
            'data': serializer.data
        }, status=status.HTTP_200_OK)

class DistrictListAPIView(APIView):
    # Public endpoint (no login needed) - see BATCH_2.md
    permission_classes = [AllowAny]
    authentication_classes = [OptionalJWTAuthentication]

    def post(self, request):
        districts = District.objects.filter(flag=True).order_by('district_name')
        serializer = DistrictSerializer(districts, many=True)
        return Response({
            'msg': 'All districts fetched successfully',
            'status': 'success',
            'data': serializer.data
        }, status=status.HTTP_200_OK)


# DELETE (SOFT DELETE)
class DistrictDeleteAPIView(APIView):
    def post(self, request):
        district_id = request.data.get('id')
        district_instance = get_object_or_404(District, id=district_id)
        district_instance.flag = False
        district_instance.save()
        return Response({
            'msg': 'District deleted successfully',
            'status': 'success'
        }, status=status.HTTP_200_OK)
    

# Taluka 



# CREATE
class TalukaCreateAPIView(APIView):
    def post(self, request):
        state_id = request.data.get('state')
        district_id = request.data.get('district')

        if not all([state_id, district_id]):
            return Response({'msg': 'State and District IDs are required', 'status': 'error'}, status=400)

        if not State.objects.filter(id=state_id, is_active=True, flag=True).exists():
            return Response({'msg': 'Invalid or inactive state ID', 'status': 'error'}, status=400)

        if not District.objects.filter(id=district_id, is_active=True, flag=True).exists():
            return Response({'msg': 'Invalid or inactive district ID', 'status': 'error'}, status=400)

        serializer = TalukaSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({'msg': 'Taluka created successfully', 'status': 'success', 'data': serializer.data}, status=201)
        return Response({'msg': 'Validation failed', 'status': 'error', 'errors': serializer.errors}, status=400)


# UPDATE
class TalukaUpdateAPIView(APIView):
    def post(self, request):
        taluka_id = request.data.get('id')
        if not taluka_id:
            return Response({'msg': 'Taluka ID is required', 'status': 'error'}, status=400)

        taluka_instance = get_object_or_404(Taluka, id=taluka_id)

        state_id = request.data.get('state')
        district_id = request.data.get('district')

        if state_id and not State.objects.filter(id=state_id, is_active=True, flag=True).exists():
            return Response({'msg': 'Invalid or inactive state ID', 'status': 'error'}, status=400)

        if district_id and not District.objects.filter(id=district_id, is_active=True, flag=True).exists():
            return Response({'msg': 'Invalid or inactive district ID', 'status': 'error'}, status=400)

        serializer = TalukaSerializer(taluka_instance, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response({'msg': 'Taluka updated successfully', 'status': 'success', 'data': serializer.data}, status=200)
        return Response({'msg': 'Validation failed', 'status': 'error', 'errors': serializer.errors}, status=400)


# RETRIEVE SINGLE
class TalukaRetrieveAPIView(APIView):
    # Public endpoint (no login needed) - see BATCH_2.md
    permission_classes = [AllowAny]
    authentication_classes = [OptionalJWTAuthentication]

    def post(self, request):
        taluka_id = request.data.get('id')
        taluka_instance = get_object_or_404(Taluka, id=taluka_id)
        serializer = TalukaSerializer(taluka_instance)
        return Response({'msg': 'Taluka fetched successfully', 'status': 'success', 'data': serializer.data}, status=200)


# RETRIEVE ALL
class TalukaListAPIView(APIView):
    # Public endpoint (no login needed) - see BATCH_2.md
    permission_classes = [AllowAny]
    authentication_classes = [OptionalJWTAuthentication]

    def post(self, request):
        talukas = Taluka.objects.filter(flag=True).order_by('taluka_name')
        serializer = TalukaSerializer(talukas, many=True)
        return Response({'msg': 'All talukas fetched successfully', 'status': 'success', 'data': serializer.data}, status=200)


class TalukaListActiveAPIView(APIView):
    # Public endpoint (no login needed) - see BATCH_2.md
    permission_classes = [AllowAny]
    authentication_classes = [OptionalJWTAuthentication]

    def post(self, request):
        talukas = Taluka.objects.filter(is_active=True, flag=True).order_by('taluka_name')
        serializer = TalukaSerializer(talukas, many=True)
        return Response({'msg': 'All talukas fetched successfully', 'status': 'success', 'data': serializer.data}, status=200)


# DELETE (Soft delete)
class TalukaDeleteAPIView(APIView):
    def post(self, request):
        taluka_id = request.data.get('id')
        taluka_instance = get_object_or_404(Taluka, id=taluka_id)
        taluka_instance.flag = False
        taluka_instance.save()
        return Response({'msg': 'Taluka deleted successfully', 'status': 'success'}, status=200)



            



class PincodeLookupAPIView(APIView):

    permission_classes = [AllowAny]

    def post(self, request):

        pincode = str(
            request.data.get("pincode", "")
        ).strip()

        query = str(request.data.get("query") or "").strip()[:100]

        # Allow a locality-name search even when PIN is empty.
        if not pincode and len(query) < 2:
            return Response(
                {
                    "status": "error",
                    "message": "Enter a pincode or at least 2 characters of a locality name."
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        # Pincode validation
        if pincode and not re.fullmatch(r"[1-9][0-9]{1,5}", pincode):
            return Response(
                {
                    "status": "error",
                    "message": "Enter 2 to 6 digits of a valid pincode."
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        # Fetch locations from database
        locations = LocationMaster.objects.filter(
            pincode__startswith=pincode,
            is_active=True,
            flag=True
        ).select_related(
            "state",
            "district",
            "taluka"
        ).order_by(
            "locality",
            "office_name"
        )

        # Keep full-PIN lookups complete. Limit only broad prefix searches.
        partial = len(pincode) < 6
        if partial:
            from django.db.models import Q

            if query:
                locations = locations.filter(
                    Q(locality__icontains=query)
                    | Q(office_name__icontains=query)
                    | Q(district__district_name__icontains=query)
                    | Q(taluka__taluka_name__icontains=query)
                    | Q(pincode__startswith=query)
                )
            locations = locations.order_by("pincode", "locality", "office_name", "id")
            rows = list(locations[:51])
            has_more = len(rows) > 50
            locations = rows[:50]
        else:
            has_more = False

        serializer = LocationMasterSerializer(
            locations,
            many=True
        )

        data = serializer.data

        # Pincode not found
        if not data and not partial:
            return Response(
                {
                    "status": "error",
                    "message": "No location found for this pincode.",
                    "pincode": pincode,
                    "count": 0,
                    "data": []
                },
                status=status.HTTP_404_NOT_FOUND
            )

        return Response(
            {
                "status": "success",
                "message": "Location data fetched successfully.",
                "pincode": pincode,
                "count": len(data),
                "has_more": has_more,
                "data": data
            },
            status=status.HTTP_200_OK
        )            
        
class PincodeSearchAPIView(APIView):

    permission_classes = [AllowAny]

    def post(self, request):

        pincode = str(
            request.data.get("pincode", "")
        ).strip()

        if not re.fullmatch(r"[1-9][0-9]{0,5}", pincode):
            return Response(
                {
                    "status": "error",
                    "message": "Enter a valid pincode prefix."
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        pincodes = list(
            LocationMaster.objects.filter(
                pincode__startswith=pincode,
                is_active=True,
                flag=True
            )
            .order_by("pincode")
            .values_list("pincode", flat=True)
            .distinct()[:30]
        )

        return Response(
            {
                "status": "success",
                "count": len(pincodes),
                "data": pincodes
            },
            status=status.HTTP_200_OK
        )        

from accounts.utils import IsSuperAdmin
from .serializers import ManualLocationSerializer


class ManualLocationCreateAPIView(APIView):
    permission_classes = [IsSuperAdmin]

    def post(self, request):
        serializer = ManualLocationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        location = serializer.save()
        return Response({
            "status": "success",
            "message": "Location saved successfully.",
            "data": LocationMasterSerializer(location).data,
        }, status=status.HTTP_200_OK)
