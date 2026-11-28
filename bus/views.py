from school_attendance.utils import debug_log, now_ist, safe_error  # batch 5
import cv2
from school_attendance.storage import read_image_cv2
from django.forms import ValidationError
from django.shortcuts import render

import numpy as np
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

from school_profile.filters import apply_filters
from teachar_attendance.utils import compare_faces, detect_and_encode_face
from .models import Bus, DriverAttendance
from .serializers import BusSerializer, DriverAttendanceSerializer

class BusCreateView(APIView):
    """API to create a new bus using a POST request."""

    def post(self, request):
        try:
            serializer = BusSerializer(data=request.data)

            if serializer.is_valid():
                serializer.save()
                return Response({
                    "msg": "Bus created successfully.",
                    "status": "success",
                    "data": serializer.data
                }, status=status.HTTP_201_CREATED)
            
            return Response({
                "msg": "Validation error.",
                "status": "error",
                "errors": serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)

        except Exception as e:
            return Response({
                "msg": "An error occurred.",
                "status": "error",
                "error_details": safe_error(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)




class BusUpdateView(APIView):
    """API to update an existing bus using a POST request (with bus ID)."""

    def post(self, request):
        try:

            debug_log("data in bus",request.data)
            bus_id = request.data.get("id")  # Get bus ID from request

            if not bus_id:
                return Response({
                    "msg": "Bus ID is required.",
                    "status": "error",
                    "data": []
                }, status=status.HTTP_400_BAD_REQUEST)

            try:
                bus = Bus.objects.get(id=bus_id)
            except Bus.DoesNotExist:
                return Response({
                    "msg": "Bus not found.",
                    "status": "error",
                    "data": []
                }, status=status.HTTP_404_NOT_FOUND)

            # Update the bus details
            serializer = BusSerializer(bus, data=request.data, partial=True)  # `partial=True` allows partial updates

            if serializer.is_valid():
                serializer.save()
                return Response({
                    "msg": "Bus updated successfully.",
                    "status": "success",
                    "data": serializer.data
                }, status=status.HTTP_200_OK)

            return Response({
                "msg": "Validation error.",
                "status": "error",
                "errors": serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)

        except Exception as e:
            return Response({
                "msg": "An error occurred.",
                "status": "error",
                "error_details": safe_error(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import Bus
from .serializers import BusSerializer

class BusRetrieveView(APIView):
    """API to retrieve a single bus using a POST request."""

    def post(self, request):
        try:
            bus_id = request.data.get("id")  # Get bus ID from request

            if not bus_id:
                return Response({
                    "msg": "Bus ID is required.",
                    "status": "error",
                    "data": []
                }, status=status.HTTP_400_BAD_REQUEST)

            try:
                bus = Bus.objects.get(id=bus_id)
                serializer = BusSerializer(bus, context={'request': request})
                return Response({
                    "msg": "Bus retrieved successfully.",
                    "status": "success",
                    "data": serializer.data,
                }, status=status.HTTP_200_OK)
            except Bus.DoesNotExist:
                return Response({
                    "msg": "Bus not found.",
                    "status": "error",
                    "data": [],
                }, status=status.HTTP_404_NOT_FOUND)

        except Exception as e:
            return Response({
                "msg": "An error occurred.",
                "status": "error",
                "error_details": safe_error(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import Bus
from .serializers import BusSerializer,DriverSerializer2

class BusRetrieveBySchoolView(APIView):
    """API to retrieve all buses for a specific school using POST request."""

    def post(self, request):
        try:
            school_id = request.data.get("school_id")  # Get school ID from request

            if not school_id:
                return Response({
                    "msg": "School ID is required.",
                    "status": "error",
                    "data": []
                }, status=status.HTTP_400_BAD_REQUEST)

            # Retrieve all buses for the given school ID
            buses = Bus.objects.filter(school_id=school_id,is_active=True)

            if not buses.exists():
                return Response({
                    "msg": "No buses found for this school.",
                    "status": "error",
                    "data": []
                }, status=status.HTTP_404_NOT_FOUND)

            serializer = BusSerializer(buses, many=True, context={'request': request})
            return Response({
                "msg": "Buses retrieved successfully.",
                "status": "success",
                "data": serializer.data,
            }, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({
                "msg": "An error occurred.",
                "status": "error",
                "error_details": safe_error(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)



from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import Bus

class SoftDeleteBusView(APIView):
    """API to soft delete a bus by setting is_active=False."""

    def post(self, request):
        try:
            bus_id = request.data.get("bus_id")  # Get bus ID from request

            if not bus_id:
                return Response({
                    "msg": "Bus ID is required.",
                    "status": "error",
                    "data": []
                }, status=status.HTTP_400_BAD_REQUEST)

            try:
                bus = Bus.objects.get(id=bus_id)
                bus.soft_delete()  # Perform soft delete
                return Response({
                    "msg": "Bus soft deleted successfully.",
                    "status": "success",
                    "data": {"bus_id": bus_id, "is_active": bus.is_active}
                }, status=status.HTTP_200_OK)

            except Bus.DoesNotExist:
                return Response({
                    "msg": "Bus not found.",
                    "status": "error",
                    "data": []
                }, status=status.HTTP_404_NOT_FOUND)

        except Exception as e:
            return Response({
                "msg": "An error occurred.",
                "status": "error",
                "error_details": safe_error(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)



class BusFilterView(APIView): 
    def post(self, request, *args, **kwargs):
        try:
            # Extract filters from the request body
            filters = request.data.get("filters", {})
           

            if not isinstance(filters, dict):
                raise ValidationError("Filters must be a dictionary.")

            # Apply dynamic filters
            queryset = apply_filters(Bus, filters)
            debug_log("Result Count:", queryset.count())

            # Serialize the filtered data
            serializer = BusSerializer(queryset, many=True)
            return Response({"success": True, "data": serializer.data}, status=200)

        except Exception as e:
            return Response({"success": False, "error": safe_error(e)}, status=400)




# ///////////////////////////////////////////////////////////////////////////////////
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.db import transaction
from rest_framework.permissions import AllowAny
from accounts.models import User
from accounts.utils import (AuthError, SettingsScopedThrottle, authenticate, create_account, issue_tokens,
                            locked_response, own_profile_id, update_account, username_taken)
from .models import Driver  # Adjust this based on your app structure


# ---- Driver login account helpers (login data is stored on accounts.User) ----
def validate_driver_credentials(username, password, driver=None):
    """Returns an error message or None. Drivers may exist without a login."""
    username = (username or '').strip()
    has_account = bool(driver and driver.user_id)
    if not has_account and bool(username) != bool(password):
        return 'Both username and password are required to create a driver login.'
    if username and username_taken(username, exclude_user_id=driver.user_id if has_account else None):
        return 'A user with this username already exists.'
    return None


def save_driver_credentials(driver, username=None, password=None):
    """Create or update the driver's login (call inside transaction.atomic())."""
    username = (username or '').strip() or None
    password = password or None
    if not username and not password:
        return
    if driver.user_id:
        update_account(driver.user, username=username, password=password,
                       first_name=(driver.name or '')[:150], school=driver.school)
    else:
        driver.user = create_account(role=User.Role.DRIVER, username=username, password=password,
                                     first_name=(driver.name or '')[:150], school=driver.school)
        driver.save(update_fields=['user'])


class DriverLoginView(APIView):
    """
    Driver login. Authenticates against accounts.User (role=DRIVER) and returns
    the same payload as before plus access_token/refresh_token.
    Passwords are now hashed (previously compared as plain text).
    """
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [SettingsScopedThrottle]  # batch 5: 20 login attempts / min per IP
    throttle_scope = 'login'

    def post(self, request):
        name = request.data.get("username")
        password = request.data.get("password")

        if not name or not password:
            return Response({
                "message": "Name and password are required.",
                "status": "error"
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            user = authenticate(name, password, role=User.Role.DRIVER)
            driver = Driver.objects.get(user=user, is_active=True)
        except AuthError as exc:
            if exc.code == AuthError.LOCKED:  # batch 5
                return locked_response(exc)
            if exc.code == AuthError.INVALID_PASSWORD:
                return Response({
                    "message": "Invalid password.",
                    "status": "error"
                }, status=status.HTTP_401_UNAUTHORIZED)
            return Response({
                "message": "Driver not found.",
                "status": "error"
            }, status=status.HTTP_404_NOT_FOUND)
        except Driver.DoesNotExist:
            return Response({
                "message": "Driver not found.",
                "status": "error"
            }, status=status.HTTP_404_NOT_FOUND)

        serializer = DriverSerializer2(driver, context={'request': request})
        tokens = issue_tokens(user)
        return Response({
            "msg": "Login successful.",
            "status": "success",
            "data": serializer.data,
            "access_token": tokens["access_token"],
            "refresh_token": tokens["refresh_token"],
        }, status=status.HTTP_200_OK)


class DriverAssignedBusListView(APIView):
    def post(self, request, *args, **kwargs):
        driver_id = request.data.get("driver_id")

        if not driver_id:
            return Response({
                'message': 'Driver ID is required.',
                'status': 'error'
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            driver = Driver.objects.get(id=driver_id, is_active=True)
            assigned_buses = driver.assigned_buses.all()

            if not assigned_buses.exists():
                return Response({
                    'message': 'No buses assigned to this driver.',
                    'status': 'error'
                }, status=status.HTTP_404_NOT_FOUND)

            bus_data = []
            for bus in assigned_buses:
                # Try to get the active route linked to this bus
                route = bus.route.filter(is_active=True).first()

                bus_data.append({
                    'id': bus.id,
                    'bus_number': bus.bus_number,
                    'route_id': route.id if route else None,
                    'route_name': route.route_name if route else None
                })

            return Response({
                'msg': 'Driver assigned buses fetched successfully.',
                'status': 'success',
                'data': bus_data
            }, status=status.HTTP_200_OK)

        except Driver.DoesNotExist:
            return Response({
                'message': 'Driver not found.',
                'status': 'error'
            }, status=status.HTTP_404_NOT_FOUND)

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import Driver, Bus
from .serializers import DriverSerializer

# class CreateDriverView(APIView):
#     """API to create a new driver."""

#     def post(self, request):
#         try: 
#             data = request.data  # Get request data

#             # Extract data fields
#             name = data.get("name")
#             phone = data.get("phone")
#             license_number = data.get("license_number")
#             # assigned_bus_id = data.get("assigned_bus")  # Optional field
#             username = data.get("username")
#             password = data.get("password")
#             assigned_bus_ids = data.get("assigned_buses", [])  # List of bus IDs
           
#             aadhar_card_number = data.get("aadhar_card_number")
#             address = data.get("address")

#             if not all([name, phone, license_number]):  # Validate required fields
#                 return Response({
#                     "msg": "Name, phone, and license number are required.",
#                     "status": "error",
#                     "data": []
#                 }, status=status.HTTP_400_BAD_REQUEST)

#             # Check if phone or license_number is already in use
#             if Driver.objects.filter(phone=phone, is_active=True).exists():
#                 return Response({
#                     "msg": "Phone number already exists.",
#                     "status": "error"
#                 }, status=status.HTTP_400_BAD_REQUEST)

#             if Driver.objects.filter(license_number=license_number, is_active=True).exists():
#                 return Response({
#                     "msg": "License number already exists.",
#                     "status": "error"
#                 }, status=status.HTTP_400_BAD_REQUEST)

#             # assigned_bus = None
#             # if assigned_bus_id:  # If a bus ID is provided, check if it exists
#             #     try:
#             #         assigned_bus = Bus.objects.get(id=assigned_bus_id)
#             #     except Bus.DoesNotExist:
#             #         return Response({
#             #             "msg": "Assigned bus not found.",
#             #             "status": "error"
#             #         }, status=status.HTTP_404_NOT_FOUND)


#              # Validate buses
#             buses = Bus.objects.filter(id__in=assigned_bus_ids)
#             found_ids = list(buses.values_list('id', flat=True))
#             missing_ids = list(set(assigned_bus_ids) - set(found_ids))

#             if missing_ids:
#                 return Response({
#                     "msg": "Some assigned bus IDs do not exist.",
#                     "status": "error",
#                     "missing_bus_ids": missing_ids
#                 }, status=status.HTTP_400_BAD_REQUEST)


#             # Create and save driver instance
#             driver = Driver.objects.create(
#                 name=name,
#                 phone=phone,
#                 license_number=license_number,
#                 username=username,
#                 password=password,
#                 aadhar_card_number=aadhar_card_number,
#                 address=address
#             )

#              # Assign buses (already validated)
#             driver.assigned_buses.set(buses)


#             serializer = DriverSerializer(driver, context={'request': request})
#             return Response({
#                 "msg": "Driver created successfully.",
#                 "status": "success",
#                 "data": serializer.data
#             }, status=status.HTTP_201_CREATED)

#         except Exception as e:
#             return Response({
#                 "msg": "An error occurred.",
#                 "status": "error",
#                 "error_details": str(e)
#             }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class CreateDriverView(APIView):
    """API to create a new driver."""

    def post(self, request):
        try:
            data = request.data
            files = request.FILES

            # Extract required fields
            name = data.get("name")
            phone = data.get("phone")
            license_number = data.get("license_number")

            # Validate required fields
            if not all([name, phone, license_number]):
                return Response({
                    "msg": "Name, phone, and license number are required.",
                    "status": "error",
                    "data": []
                }, status=status.HTTP_400_BAD_REQUEST)

            # Check for duplicates
            # if Driver.objects.filter(phone=phone, is_active=True).exists():
            #     return Response({
            #         "msg": "Phone number already exists.",
            #         "status": "error"
            #     }, status=status.HTTP_400_BAD_REQUEST)

            # if Driver.objects.filter(license_number=license_number, is_active=True).exists():
            #     return Response({
            #         "msg": "License number already exists.",
            #         "status": "error"
            #     }, status=status.HTTP_400_BAD_REQUEST)

            # Optional fields
            username = data.get("username")
            password = data.get("password")
            assigned_bus_ids = data.get("assigned_buses", [])
            assigned_bus_ids = [int(bus_id) for bus_id in data.get("assigned_buses", []) if str(bus_id).isdigit()]
            aadhar_card_number = data.get("aadhar_card_number")
            address = data.get("address")
            alternate_contact = data.get("alternate_contact")
            gender = data.get("gender")
            blood_group = data.get("blood_group")
            joining_date = data.get("joining_date")  # Expecting "YYYY-MM-DD"
            pan_number = data.get("pan_number")
            profile_photo = files.get("profile_photo")  # Uploaded file
            school_id = data.get("school")  # Uploaded file

            # Validate buses
            buses = Bus.objects.filter(id__in=assigned_bus_ids)
            found_ids = list(buses.values_list('id', flat=True))
            missing_ids = list(set(assigned_bus_ids) - set(found_ids))

            if missing_ids:
                return Response({
                    "msg": "Some assigned bus IDs do not exist.",
                    "status": "error",
                    "missing_bus_ids": missing_ids
                }, status=status.HTTP_400_BAD_REQUEST)

            # Validate login credentials (stored on accounts.User, not on Driver)
            credentials_error = validate_driver_credentials(username, password)
            if credentials_error:
                return Response({
                    "msg": credentials_error,
                    "status": "error",
                    "data": []
                }, status=status.HTTP_400_BAD_REQUEST)

            # Create driver
            with transaction.atomic():
                driver = Driver.objects.create(
                    name=name,
                    phone=phone,
                    license_number=license_number,
                    aadhar_card_number=aadhar_card_number,
                    address=address,
                    alternate_contact=alternate_contact,
                    gender=gender,
                    blood_group=blood_group,
                    joining_date=joining_date,
                    pan_number=pan_number,
                    profile_photo=profile_photo,
                    school_id=school_id
                )

                # Assign buses
                driver.assigned_buses.set(buses)

                # Create the driver's login account
                save_driver_credentials(driver, username, password)

            # Serialize and return
            serializer = DriverSerializer(driver, context={'request': request})
            return Response({
                "msg": "Driver created successfully.",
                "status": "success",
                "data": serializer.data
            }, status=status.HTTP_201_CREATED)

        except Exception as e:
            return Response({
                "msg": "An error occurred.",
                "status": "error",
                "error_details": safe_error(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

# ////////////////////////////////////////////////////////////////////////

# class UpdateDriverView(APIView):
#     """API to update an existing driver's details."""

#     def post(self, request):
#         try:
#             data = request.data
#             driver_id = data.get("id")  # Driver ID to update

#             if not driver_id:
#                 return Response({
#                     "msg": "Driver ID is required.",
#                     "status": "error",
#                     "data": []
#                 }, status=status.HTTP_400_BAD_REQUEST)

#             # Check if the driver exists
#             try:
#                 driver = Driver.objects.get(id=driver_id)
#                 serializer = DriverSerializer(driver, context={'request': request})
#                 print("data",serializer.data)
#             except Driver.DoesNotExist:
#                 return Response({
#                     "msg": "Driver not found.",
#                     "status": "error"
#                 }, status=status.HTTP_404_NOT_FOUND)

#             # Extract updated fields (keep old value if not provided)
#             driver.name = data.get("name", driver.name)
#             driver.username = data.get("username", driver.username)
#             driver.password = data.get("password", driver.password)
#             driver.phone = data.get("phone", driver.phone)
#             driver.license_number = data.get("license_number", driver.license_number)
#             driver.aadhar_card_number = data.get("aadhar_card_number", driver.aadhar_card_number)
#             driver.address = data.get("address", driver.address)

#             # assigned_bus_id = data.get("assigned_bus")
            
#             # print("bus",assigned_bus_id)


          
#             # if assigned_bus_id and Driver.objects.filter(assigned_bus_id=assigned_bus_id, is_active=True).exclude(id=driver_id).exists():
#             #     return Response({
#             #         "msg": "Assigned bus is already assigned to another driver.",
#             #         "status": "error"
#             #     }, status=status.HTTP_400_BAD_REQUEST)
            
#             # Ensure phone number and license number are unique (excluding self)
#             if Driver.objects.filter(phone=driver.phone,is_active=True).exclude(id=driver_id).exists():
#                 return Response({
#                     "msg": "Phone number already exists.",
#                     "status": "error"
#                 }, status=status.HTTP_400_BAD_REQUEST)

#             if Driver.objects.filter(license_number=driver.license_number,is_active=True).exclude(id=driver_id).exists():
#                 return Response({
#                     "msg": "License number already exists.",
#                     "status": "error"
#                 }, status=status.HTTP_400_BAD_REQUEST)

#             # Assigned buses logic
#             assigned_bus_ids = data.get("assigned_buses", [])


#             if assigned_bus_ids:
#                 buses = Bus.objects.filter(id__in=assigned_bus_ids)
#                 found_ids = list(buses.values_list('id', flat=True))
#                 missing_ids = list(set(assigned_bus_ids) - set(found_ids))

#                 if missing_ids:
#                     return Response({
#                         "msg": "Some assigned bus IDs do not exist.",
#                         "status": "error",
#                         "missing_bus_ids": missing_ids
#                     }, status=status.HTTP_400_BAD_REQUEST)

#                 # Assign buses to driver
#                 driver.assigned_buses.set(buses)

#             # Assign bus if provided
#             # if assigned_bus_id:
#             #     try:
#             #         assigned_bus = Bus.objects.get(id=assigned_bus_id)
#             #         driver.assigned_bus = assigned_bus
#             #     except Bus.DoesNotExist:
#             #         return Response({
#             #             "msg": "Assigned bus not found.",
#             #             "status": "error"
#             #         }, status=status.HTTP_404_NOT_FOUND)
#             # else:
#             #     driver.assigned_bus = None  # Remove bus assignment if not provided

#             driver.save()  # Save updated driver
#             serializer = DriverSerializer(driver, context={'request': request})

#             return Response({
#                 "msg": "Driver updated successfully.",
#                 "status": "success",
#                 "data": serializer.data
#             }, status=status.HTTP_200_OK)

#         except Exception as e:
#             return Response({
#                 "msg": "An error occurred.",
#                 "status": "error",
#                 "error_details": str(e)
#             }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class UpdateDriverView(APIView):
    """API to update an existing driver's details."""

    def post(self, request):
        try:
           
            data = request.data
            files = request.FILES
            debug_log("data  driver",request.data)
            driver_id = data.get("id")  # Driver ID to update

            if not driver_id:
                return Response({
                    "msg": "Driver ID is required.",
                    "status": "error",
                    "data": []
                }, status=status.HTTP_400_BAD_REQUEST)

            # Check if the driver exists
            try:
                driver = Driver.objects.get(id=driver_id)
            except Driver.DoesNotExist:
                return Response({
                    "msg": "Driver not found.",
                    "status": "error"
                }, status=status.HTTP_404_NOT_FOUND)

            # Extract and update fields
            # Login credentials are stored on accounts.User
            new_username = data.get("username")
            new_password = data.get("password")
            credentials_error = validate_driver_credentials(new_username, new_password, driver)
            if credentials_error:
                return Response({
                    "msg": credentials_error,
                    "status": "error",
                    "data": []
                }, status=status.HTTP_400_BAD_REQUEST)

            driver.name = data.get("name", driver.name)
            driver.phone = data.get("phone", driver.phone)
            driver.license_number = data.get("license_number", driver.license_number)
            driver.aadhar_card_number = data.get("aadhar_card_number", driver.aadhar_card_number)
            driver.address = data.get("address", driver.address)
            driver.alternate_contact = data.get("alternate_contact", driver.alternate_contact)
            driver.gender = data.get("gender", driver.gender)
            driver.blood_group = data.get("blood_group", driver.blood_group)
            driver.joining_date = data.get("joining_date", driver.joining_date)
            driver.pan_number = data.get("pan_number", driver.pan_number)
            driver.school_id = data.get("school")  # Uploaded file

            # Update profile photo if new one is provided
            if "profile_photo" in files:
                driver.profile_photo = files["profile_photo"]

            # Ensure phone and license are unique (excluding self)
            # if Driver.objects.filter(phone=driver.phone, is_active=True).exclude(id=driver_id).exists():
            #     return Response({
            #         "msg": "Phone number already exists.",
            #         "status": "error"
            #     }, status=status.HTTP_400_BAD_REQUEST)

            # if Driver.objects.filter(license_number=driver.license_number, is_active=True).exclude(id=driver_id).exists():
            #     return Response({
            #         "msg": "License number already exists.",
            #         "status": "error"
            #     }, status=status.HTTP_400_BAD_REQUEST)

            # Handle assigned buses
            assigned_bus_ids = data.get("assigned_buses", [])
            assigned_bus_ids = [int(bus_id) for bus_id in data.get("assigned_buses", []) if str(bus_id).isdigit()]


            if assigned_bus_ids:
                buses = Bus.objects.filter(id__in=assigned_bus_ids)
                found_ids = list(buses.values_list('id', flat=True))
                missing_ids = list(set(assigned_bus_ids) - set(found_ids))

                if missing_ids:
                    return Response({
                        "msg": "Some assigned bus IDs do not exist.",
                        "status": "error",
                        "missing_bus_ids": missing_ids
                    }, status=status.HTTP_400_BAD_REQUEST)

                driver.assigned_buses.set(buses)

            # Save updates
            with transaction.atomic():
                driver.save()
                save_driver_credentials(driver, new_username, new_password)

            serializer = DriverSerializer(driver, context={'request': request})
            return Response({
                "msg": "Driver updated successfully.",
                "status": "success",
                "data": serializer.data
            }, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({
                "msg": "An error occurred.",
                "status": "error",
                "error_details": safe_error(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# /////////////////////////////////////////////////////////////////////////



class RetrieveDriverByIdView(APIView):
    """API to retrieve a single driver by ID."""

    def post(self, request):
        try:
            driver_id = request.data.get("id")  # Get driver ID from request

            if not driver_id:
                return Response({
                    "msg": "Driver ID is required.",
                    "status": "error",
                    "data": []
                }, status=status.HTTP_400_BAD_REQUEST)

            # Retrieve driver by ID
            try:
                driver = Driver.objects.get(id=driver_id)
                serializer = DriverSerializer(driver, context={'request': request})
                return Response({
                    "msg": "Driver retrieved successfully.",
                    "status": "success",
                    "data": serializer.data,
                }, status=status.HTTP_200_OK)
            except Driver.DoesNotExist:
                return Response({
                    "msg": "Driver not found.",
                    "status": "error",
                    "data": [],
                }, status=status.HTTP_404_NOT_FOUND)

        except Exception as e:
            return Response({
                "msg": "An error occurred.",
                "status": "error",
                "error_details": safe_error(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# ////////////////////////////////////////////////////////////////////


from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import Driver
from .serializers import DriverSerializer

class RetrieveAllDriversView(APIView):
    """API to retrieve all drivers."""

    def post(self, request):
        # school
        school_id = request.data.get("school_id")
        if not school_id:
                return Response({
                    "msg": "School ID is required.",
                    "status": "error",
                    "data": []
                }, status=status.HTTP_400_BAD_REQUEST)

        try:
            # Retrieve all drivers
            # drivers = Driver.objects.all()

            drivers = Driver.objects.filter(school_id=school_id,is_active=True)


            if not drivers.exists():
                return Response({
                    "msg": "No drivers found.",
                    "status": "error",
                    "data": []
                }, status=status.HTTP_404_NOT_FOUND)

            serializer = DriverSerializer(drivers, many=True, context={'request': request})
            return Response({
                "msg": "Drivers retrieved successfully.",
                "status": "success",
                "data": serializer.data,
            }, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({
                "msg": "An error occurred.",
                "status": "error",
                "error_details": safe_error(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# //////////////////////////////////////////////////////////////////

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import Driver

class SoftDeleteDriverView(APIView):
    """API to soft delete a driver by setting is_active=False."""

    def post(self, request):
        try:
            driver_id = request.data.get("id")  # Get driver ID from request

            if not driver_id:
                return Response({
                    "msg": "Driver ID is required.",
                    "status": "error",
                    "data": []
                }, status=status.HTTP_400_BAD_REQUEST)

            try:
                driver = Driver.objects.get(id=driver_id)
                driver.soft_delete()  # Perform soft delete
                return Response({
                    "msg": "Driver soft deleted successfully.",
                    "status": "success",
                    "data": {"driver_id": driver_id, "is_active": driver.is_active}
                }, status=status.HTTP_200_OK)

            except Driver.DoesNotExist:
                return Response({
                    "msg": "Driver not found.",
                    "status": "error",
                    "data": []
                }, status=status.HTTP_404_NOT_FOUND)

        except Exception as e:
            return Response({
                "msg": "An error occurred.",
                "status": "error",
                "error_details": safe_error(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class DriverFilterView(APIView): 
    def post(self, request, *args, **kwargs):
        try:
            # Extract filters from the request body
            filters = request.data.get("filters", {})
           

            if not isinstance(filters, dict):
                raise ValidationError("Filters must be a dictionary.")

            # Apply dynamic filters
            queryset = apply_filters(Driver, filters)
            debug_log("Result Count:", queryset.count())

            # Serialize the filtered data
            serializer = DriverSerializer(queryset, many=True)
            return Response({"success": True, "data": serializer.data}, status=200)

        except Exception as e:
            return Response({"success": False, "error": safe_error(e)}, status=400)


# //////////////////////////////////////////////////////////////////////////////


from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import Route
from .serializers import RouteSerializer
from datetime import time
# ✅ Create Route API


class CreateRouteView(APIView):
    """API to create a new Route."""

    def post(self, request):
        try:
            bus_id = request.data.get("bus")
            pickup_time = request.data.get("pickup_time")
            drop_time = request.data.get("drop_time")

            if not (bus_id and pickup_time and drop_time):
                return Response({
                    "msg": "Bus, pickup_time, and drop_time are required.",
                    "status": "error"
                }, status=status.HTTP_400_BAD_REQUEST)

            pickup_time = time.fromisoformat(pickup_time)
            drop_time = time.fromisoformat(drop_time)

            # Check if the bus is already assigned to another active route
            # if Route.objects.filter(bus_id=bus_id, is_active=True).exists():
            #     return Response({
            #         "msg": "This bus is already assigned to an active route.",
            #         "status": "error",
            #     }, status=status.HTTP_400_BAD_REQUEST)

            existing_routes = Route.objects.filter(bus_id=bus_id, is_active=True)

            for route in existing_routes:
                existing_pickup = route.pickup_time
                existing_drop = route.drop_time

                debug_log("route",route.pickup_time)
                debug_log("drop_time",route.drop_time)
                    # Skip if existing times are missing
                if not existing_pickup or not existing_drop:
                    continue
                # Check for overlapping times
                if not (drop_time <= existing_pickup or pickup_time >= existing_drop):
                    return Response({
                        "msg": "This bus is already assigned to another route with overlapping times.",
                        "status": "error",
                    }, status=status.HTTP_400_BAD_REQUEST)
            
            serializer = RouteSerializer(data=request.data)
            if serializer.is_valid():
                serializer.save()
                return Response({
                    "msg": "Route created successfully.",
                    "status": "success",
                    "data": serializer.data,
                }, status=status.HTTP_201_CREATED)
            return Response({
                "msg": "Validation failed.",
                "status": "error",
                "errors": serializer.errors,
            }, status=status.HTTP_400_BAD_REQUEST)

        except Exception as e:
            return Response({
                "msg": "An error occurred while creating the route.",
                "status": "error",
                "error_details": safe_error(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# # ✅ Update Route API
# class UpdateRouteView(APIView):
#     """API to update an existing Route."""

#     def post(self, request):
#         try:
#             route_id = request.data.get("id")
#             if not route_id:
#                 return Response({
#                     "msg": "Route ID is required.",
#                     "status": "error",
#                     "data": []
#                 }, status=status.HTTP_400_BAD_REQUEST)

            
#             route = Route.objects.get(id=route_id)
#             serializer = RouteSerializer(route, data=request.data, partial=True)

#             if serializer.is_valid():
#                 serializer.save()
#                 return Response({
#                     "msg": "Route updated successfully.",
#                     "status": "success",
#                     "data": serializer.data,
#                 }, status=status.HTTP_200_OK)
#             return Response({
#                 "msg": "Validation failed.",
#                 "status": "error",
#                 "errors": serializer.errors,
#             }, status=status.HTTP_400_BAD_REQUEST)

#         except Route.DoesNotExist:
#             return Response({
#                 "msg": "Route not found.",
#                 "status": "error",
#                 "data": []
#             }, status=status.HTTP_404_NOT_FOUND)

#         except Exception as e:
#             return Response({
#                 "msg": "An error occurred while updating the route.",
#                 "status": "error",
#                 "error_details": str(e),
#             }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import Route
from .serializers import RouteSerializer

class UpdateRouteView(APIView):
    """API to update an existing Route."""

    def post(self, request):
        try:
            route_id = request.data.get("id")
            if not route_id:
                return Response({
                    "msg": "Route ID is required.",
                    "status": "error",
                    "data": []
                }, status=status.HTTP_400_BAD_REQUEST)

            # Check if the route exists
            try:
                route = Route.objects.get(id=route_id)
            except Route.DoesNotExist:
                return Response({
                    "msg": "Route not found.",
                    "status": "error",
                    "data": []
                }, status=status.HTTP_404_NOT_FOUND)

            # Get the new bus ID from request data (if provided)
            new_bus_id = request.data.get("bus")

            # Validate that the new bus is not already assigned to another active route
            if new_bus_id and new_bus_id != route.bus_id:  # Check only if bus is being changed
                if Route.objects.filter(bus_id=new_bus_id, is_active=True).exclude(id=route_id).exists():
                    return Response({
                        "msg": "This bus is already assigned to an active route.",
                        "status": "error",
                    }, status=status.HTTP_400_BAD_REQUEST)

            # Proceed with updating the route
            serializer = RouteSerializer(route, data=request.data, partial=True)
            if serializer.is_valid():
                serializer.save()
                return Response({
                    "msg": "Route updated successfully.",
                    "status": "success",
                    "data": serializer.data,
                }, status=status.HTTP_200_OK)

            return Response({
                "msg": "Validation failed.",
                "status": "error",
                "errors": serializer.errors,
            }, status=status.HTTP_400_BAD_REQUEST)

        except Exception as e:
            return Response({
                "msg": "An error occurred while updating the route.",
                "status": "error",
                "error_details": safe_error(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# ✅ Retrieve Single Route API
class RetrieveSingleRouteView(APIView):
    """API to retrieve a single Route by ID."""

    def post(self, request):
        try:
            route_id = request.data.get("id")
            if not route_id:
                return Response({
                    "msg": "Route ID is required.",
                    "status": "error",
                    "data": []
                }, status=status.HTTP_400_BAD_REQUEST)

            route = Route.objects.get(id=route_id)
            serializer = RouteSerializer(route)
            return Response({
                "msg": "Route retrieved successfully.",
                "status": "success",
                "data": serializer.data,
            }, status=status.HTTP_200_OK)

        except Route.DoesNotExist:
            return Response({
                "msg": "Route not found.",
                "status": "error",
                "data": []
            }, status=status.HTTP_404_NOT_FOUND)

        except Exception as e:
            return Response({
                "msg": "An error occurred while retrieving the route.",
                "status": "error",
                "error_details": safe_error(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# ✅ Retrieve All Routes API
class RetrieveAllRoutesView(APIView):
    """API to retrieve all active Routes."""
    
    def post(self, request):
        school_id = request.data.get("school_id")
        if not school_id:
                return Response({
                    "msg": "School ID is required.",
                    "status": "error",
                    "data": []
                }, status=status.HTTP_400_BAD_REQUEST)
        try:
            routes = Route.objects.filter(school_id=school_id,is_active=True)
            serializer = RouteSerializer(routes, many=True)
            return Response({
                "msg": "All active routes retrieved successfully.",
                "status": "success",
                "data": serializer.data,
            }, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({
                "msg": "An error occurred while retrieving routes.",
                "status": "error",
                "error_details": safe_error(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# ✅ Soft Delete Route API
class SoftDeleteRouteView(APIView):
    """API to soft delete a Route by setting is_active=False."""

    def post(self, request):
        try:
            route_id = request.data.get("id")
            if not route_id:
                return Response({
                    "msg": "Route ID is required.",
                    "status": "error",
                    "data": []
                }, status=status.HTTP_400_BAD_REQUEST)

            route = Route.objects.get(id=route_id)
            route.soft_delete()
            return Response({
                "msg": "Route soft deleted successfully.",
                "status": "success",
                "data": {"route_id": route_id, "is_active": route.is_active}
            }, status=status.HTTP_200_OK)

        except Route.DoesNotExist:
            return Response({
                "msg": "Route not found.",
                "status": "error",
                "data": []
            }, status=status.HTTP_404_NOT_FOUND)

        except Exception as e:
            return Response({
                "msg": "An error occurred while soft deleting the route.",
                "status": "error",
                "error_details": safe_error(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class RouteFilterView(APIView): 
    def post(self, request, *args, **kwargs):
        try:
            # Extract filters from the request body
            filters = request.data.get("filters", {})
           

            if not isinstance(filters, dict):
                raise ValidationError("Filters must be a dictionary.")

            # Apply dynamic filters
            queryset = apply_filters(Route, filters)
            debug_log("Result Count:", queryset.count())

            # Serialize the filtered data
            serializer = RouteSerializer(queryset, many=True)
            return Response({"success": True, "data": serializer.data}, status=200)

        except Exception as e:
            return Response({"success": False, "error": safe_error(e)}, status=400)


# ////////////////////////////////////////////////////////////////////////////////

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import BusStop
from .serializers import BusStopSerializer

# ✅ Create BusStop API
class CreateBusStopView(APIView):
    """API to create a new Bus Stop."""

    def post(self, request):
        try:
            serializer = BusStopSerializer(data=request.data)
            if serializer.is_valid():
                serializer.save()
                return Response({
                    "msg": "Bus stop created successfully.",
                    "status": "success",
                    "data": serializer.data,
                }, status=status.HTTP_201_CREATED)
            return Response({
                "msg": "Validation failed.",
                "status": "error",
                "errors": serializer.errors,
            }, status=status.HTTP_400_BAD_REQUEST)

        except Exception as e:
            return Response({
                "msg": "An error occurred while creating the bus stop.",
                "status": "error",
                "error_details": safe_error(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# ✅ Update BusStop API
class UpdateBusStopView(APIView):
    """API to update an existing Bus Stop."""

    def post(self, request):
        try:
            bus_stop_id = request.data.get("id")
            if not bus_stop_id:
                return Response({
                    "msg": "Bus Stop ID is required.",
                    "status": "error",
                    "data": []
                }, status=status.HTTP_400_BAD_REQUEST)

            bus_stop = BusStop.objects.get(id=bus_stop_id)
            serializer = BusStopSerializer(bus_stop, data=request.data, partial=True)

            if serializer.is_valid():
                serializer.save()
                return Response({
                    "msg": "Bus stop updated successfully.",
                    "status": "success",
                    "data": serializer.data,
                }, status=status.HTTP_200_OK)
            return Response({
                "msg": "Validation failed.",
                "status": "error",
                "errors": serializer.errors,
            }, status=status.HTTP_400_BAD_REQUEST)

        except BusStop.DoesNotExist:
            return Response({
                "msg": "Bus Stop not found.",
                "status": "error",
                "data": []
            }, status=status.HTTP_404_NOT_FOUND)

        except Exception as e:
            return Response({
                "msg": "An error occurred while updating the bus stop.",
                "status": "error",
                "error_details": safe_error(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# ✅ Retrieve Single BusStop API
class RetrieveSingleBusStopView(APIView):
    """API to retrieve a single Bus Stop by ID."""

    def post(self, request):
        try:
            bus_stop_id = request.data.get("id")
            if not bus_stop_id:
                return Response({
                    "msg": "Bus Stop ID is required.",
                    "status": "error",
                    "data": []
                }, status=status.HTTP_400_BAD_REQUEST)

            bus_stop = BusStop.objects.get(id=bus_stop_id)
            serializer = BusStopSerializer(bus_stop)
            return Response({
                "msg": "Bus stop retrieved successfully.",
                "status": "success",
                "data": serializer.data,
            }, status=status.HTTP_200_OK)

        except BusStop.DoesNotExist:
            return Response({
                "msg": "Bus Stop not found.",
                "status": "error",
                "data": []
            }, status=status.HTTP_404_NOT_FOUND)

        except Exception as e:
            return Response({
                "msg": "An error occurred while retrieving the bus stop.",
                "status": "error",
                "error_details": safe_error(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# ✅ Retrieve All BusStops API
class RetrieveAllBusStopsView(APIView):
    """API to retrieve all active Bus Stops."""

    def post(self, request):
        school_id = request.data.get("school_id")
        if not school_id:
                return Response({
                    "msg": "School ID is required.",
                    "status": "error",
                    "data": []
                }, status=status.HTTP_400_BAD_REQUEST)
        try:
            bus_stops = BusStop.objects.filter(school_id=school_id,is_active=True)
            serializer = BusStopSerializer(bus_stops, many=True)
            return Response({
                "msg": "All active bus stops retrieved successfully.",
                "status": "success",
                "data": serializer.data,
            }, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({
                "msg": "An error occurred while retrieving bus stops.",
                "status": "error",
                "error_details": safe_error(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# ✅ Soft Delete BusStop API
class SoftDeleteBusStopView(APIView):
    """API to soft delete a Bus Stop by setting is_active=False."""

    def post(self, request):
        try:
            bus_stop_id = request.data.get("id")
            if not bus_stop_id:
                return Response({
                    "msg": "Bus Stop ID is required.",
                    "status": "error",
                    "data": []
                }, status=status.HTTP_400_BAD_REQUEST)

            bus_stop = BusStop.objects.get(id=bus_stop_id)
            bus_stop.soft_delete()
            return Response({
                "msg": "Bus stop soft deleted successfully.",
                "status": "success",
                "data": {"bus_stop_id": bus_stop_id, "is_active": bus_stop.is_active}
            }, status=status.HTTP_200_OK)

        except BusStop.DoesNotExist:
            return Response({
                "msg": "Bus Stop not found.",
                "status": "error",
                "data": []
            }, status=status.HTTP_404_NOT_FOUND)

        except Exception as e:
            return Response({
                "msg": "An error occurred while soft deleting the bus stop.",
                "status": "error",
                "error_details": safe_error(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)



class BusStopFilterView(APIView): 
    def post(self, request, *args, **kwargs):
        try:
            # Extract filters from the request body
            filters = request.data.get("filters", {})
           

            if not isinstance(filters, dict):
                raise ValidationError("Filters must be a dictionary.")

            # Apply dynamic filters
            queryset = apply_filters(BusStop, filters)
            debug_log("Result Count:", queryset.count())

            # Serialize the filtered data
            serializer = BusStopSerializer(queryset, many=True)
            return Response({"success": True, "data": serializer.data}, status=200)

        except Exception as e:
            return Response({"success": False, "error": safe_error(e)}, status=400)



# /////////////////////////////////////////////////////////////////////////////
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import BusLocation
from .serializers import BusLocationSerializer

# # ✅ Create BusLocation API
# class CreateBusLocationView(APIView):
#     """API to create a new Bus Location."""

#     def post(self, request):
#         try:
#             serializer = BusLocationSerializer(data=request.data)
#             if serializer.is_valid():
#                 serializer.save()
#                 return Response({
#                     "msg": "Bus location recorded successfully.",
#                     "status": "success",
#                     "data": serializer.data,
#                 }, status=status.HTTP_201_CREATED)
#             return Response({
#                 "msg": "Validation failed.",
#                 "status": "error",
#                 "errors": serializer.errors,
#             }, status=status.HTTP_400_BAD_REQUEST)

#         except Exception as e:
#             return Response({
#                 "msg": "An error occurred while creating the bus location.",
#                 "status": "error",
#                 "error_details": str(e),
#             }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
class CreateOrUpdateBusLocationView(APIView):
    """API to create or update a Bus Location."""

    def post(self, request):
        try:
            bus_id = request.data.get("bus")
            if not bus_id:
                return Response({
                    "msg": "Bus ID is required.",
                    "status": "error",
                }, status=status.HTTP_400_BAD_REQUEST)

            try:
                bus = Bus.objects.get(id=bus_id)  # Fetch Bus instance
            except Bus.DoesNotExist:
                return Response({"msg": "Bus not found.", "status": "error"}, status=status.HTTP_404_NOT_FOUND)

            # Prepare defaults explicitly without the raw bus ID
            defaults = {
                "latitude": request.data.get("latitude"),
                "longitude": request.data.get("longitude"),
                "is_active": request.data.get("is_active", True),
                "flag": request.data.get("flag", True),
            }

            bus_location, created = BusLocation.objects.update_or_create(
                bus=bus,  # ✅ Correct use of ForeignKey
                defaults=defaults
            )

            action = "created" if created else "updated"

            return Response({
                "msg": f"Bus location {action} successfully.",
                "status": "success",
                "data": BusLocationSerializer(bus_location).data,
            }, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)

        except Exception as e:
            return Response({
                "msg": "An error occurred while processing the bus location.",
                "status": "error",
                "error_details": safe_error(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

# ✅ Update BusLocation API
class UpdateBusLocationView(APIView):
    """API to update an existing Bus Location."""

    def post(self, request):
        try:
            bus_location_id = request.data.get("id")
            if not bus_location_id:
                return Response({
                    "msg": "Bus Location ID is required.",
                    "status": "error",
                    "data": []
                }, status=status.HTTP_400_BAD_REQUEST)

            bus_location = BusLocation.objects.get(id=bus_location_id)
            serializer = BusLocationSerializer(bus_location, data=request.data, partial=True)

            if serializer.is_valid():
                serializer.save()
                return Response({
                    "msg": "Bus location updated successfully.",
                    "status": "success",
                    "data": serializer.data,
                }, status=status.HTTP_200_OK)
            return Response({
                "msg": "Validation failed.",
                "status": "error",
                "errors": serializer.errors,
            }, status=status.HTTP_400_BAD_REQUEST)

        except BusLocation.DoesNotExist:
            return Response({
                "msg": "Bus Location not found.",
                "status": "error",
                "data": []
            }, status=status.HTTP_404_NOT_FOUND)

        except Exception as e:
            return Response({
                "msg": "An error occurred while updating the bus location.",
                "status": "error",
                "error_details": safe_error(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# ✅ Retrieve Single BusLocation API
class RetrieveBusLocationByBusIdView(APIView):
    """API to retrieve the current location of a Bus using its Bus ID."""

    def post(self, request):
        try:
            bus_id = request.data.get("id")
            if not bus_id:
                return Response({
                    "msg": "Bus ID is required.",
                    "status": "error",
                    "data": []
                }, status=status.HTTP_400_BAD_REQUEST)

            # Assuming BusLocation has a foreign key to Bus as `bus`
            bus_location = BusLocation.objects.get(bus__id=bus_id)

            location_data = {
                "latitude": bus_location.latitude,
                "longitude": bus_location.longitude,
                # Add other relevant fields if needed
            }

            return Response({
                "msg": "Bus location retrieved successfully.",
                "status": "success",
                "data": location_data,
            }, status=status.HTTP_200_OK)

        except BusLocation.DoesNotExist:
            return Response({
                "msg": "Location for the specified Bus ID not found.",
                "status": "error",
                "data": []
            }, status=status.HTTP_404_NOT_FOUND)

        except Exception as e:
            return Response({
                "msg": "An error occurred while retrieving the bus location.",
                "status": "error",
                "error_details": safe_error(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# ✅ Retrieve All BusLocations API
class RetrieveAllBusLocationsView(APIView):
    """API to retrieve all active Bus Locations."""

    def post(self, request):
        try:
            bus_locations = BusLocation.objects.filter(is_active=True)
            serializer = BusLocationSerializer(bus_locations, many=True)
            return Response({
                "msg": "All active bus locations retrieved successfully.",
                "status": "success",
                "data": serializer.data,
            }, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({
                "msg": "An error occurred while retrieving bus locations.",
                "status": "error",
                "error_details": safe_error(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# ✅ Soft Delete BusLocation API
class SoftDeleteBusLocationView(APIView):
    """API to soft delete a Bus Location by setting is_active=False."""

    def post(self, request):
        try:
            bus_location_id = request.data.get("id")
            if not bus_location_id:
                return Response({
                    "msg": "Bus Location ID is required.",
                    "status": "error",
                    "data": []
                }, status=status.HTTP_400_BAD_REQUEST)

            bus_location = BusLocation.objects.get(id=bus_location_id)
            bus_location.soft_delete()
            return Response({
                "msg": "Bus location soft deleted successfully.",
                "status": "success",
                "data": {"bus_location_id": bus_location_id, "is_active": bus_location.is_active}
            }, status=status.HTTP_200_OK)

        except BusLocation.DoesNotExist:
            return Response({
                "msg": "Bus Location not found.",
                "status": "error",
                "data": []
            }, status=status.HTTP_404_NOT_FOUND)

        except Exception as e:
            return Response({
                "msg": "An error occurred while soft deleting the bus location.",
                "status": "error",
                "error_details": safe_error(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class BusLocationFilterView(APIView): 
    def post(self, request, *args, **kwargs):
        try:
            # Extract filters from the request body
            filters = request.data.get("filters", {})
           

            if not isinstance(filters, dict):
                raise ValidationError("Filters must be a dictionary.")

            # Apply dynamic filters
            queryset = apply_filters(BusLocation, filters)
            debug_log("Result Count:", queryset.count())

            # Serialize the filtered data
            serializer = BusLocationSerializer(queryset, many=True)
            return Response({"success": True, "data": serializer.data}, status=200)

        except Exception as e:
            return Response({"success": False, "error": safe_error(e)}, status=400)



class GetLiveBusLocationView(APIView):
    """API to fetch the latest location of a bus in real-time."""

    def post(self, request):
        try:
            bus_id = request.data.get("id")
            if not bus_id:
                return Response({
                    "msg": "Bus ID is required.",
                    "status": "error"
                }, status=status.HTTP_400_BAD_REQUEST)

            bus_location = BusLocation.objects.filter(bus_id=bus_id, is_active=True).latest("timestamp")

            serializer = BusLocationSerializer(bus_location)
            return Response({
                "msg": "Live bus location retrieved.",
                "status": "success",
                "data": serializer.data
            }, status=status.HTTP_200_OK)

        except BusLocation.DoesNotExist:
            return Response({
                "msg": "No location data available for this bus.",
                "status": "error"
            }, status=status.HTTP_404_NOT_FOUND)

        except Exception as e:
            return Response({
                "msg": "An error occurred while retrieving the bus location.",
                "status": "error",
                "error_details": safe_error(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)



# /////////////////////////////////////////////////////////////////////////////////


# For Driver Attendance 

from collections import defaultdict
from sqlite3 import IntegrityError
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.utils import timezone
from rest_framework.parsers import MultiPartParser, FormParser
from django.shortcuts import get_object_or_404

from django.template.loader import render_to_string
from django.http import HttpResponse, JsonResponse
from datetime import date, datetime, timedelta
from django.db.models import Q, Count
from django.core.management.base import BaseCommand
from django.views.decorators.csrf import csrf_exempt
from django.db.models.functions import TruncDate
import cv2
from PIL import Image
import numpy as np
from datetime import datetime
from django.utils.timezone import make_aware
from django.db.models import F
from rest_framework.parsers import JSONParser

from school_profile.models import schoolDetails
from school_leave_calendar.models import SchoolLeaveCalendar
from teachar_attendance.utils import compare_faces, detect_and_encode_face


class AttendanceCreateView(APIView):
    parser_classes = (MultiPartParser, FormParser)

    def post(self, request, *args, **kwargs):
        user_id = own_profile_id(request, 'DRIVER') or request.data.get('user')  # batch 2: driver = self
        date = request.data.get('date')
        photo = request.FILES.get('photo')

        if not user_id or not photo:
            return Response({'msg': 'User ID and photo are required', 'status': 'error'}, status=status.HTTP_400_BAD_REQUEST)

        # Validate date format
        try:
            provided_date = datetime.strptime(date, '%Y-%m-%d').date()
        except ValueError:
            return Response({'msg': 'Invalid date format', 'status': 'error'}, status=status.HTTP_400_BAD_REQUEST)

        current_date = now_ist().date()
        current_time = now_ist().strftime('%I:%M:%S %p')

        if provided_date != current_date:
            return Response({'msg': f'Please set today\'s date: {current_date.strftime("%d-%m-%Y")}'}, status=status.HTTP_400_BAD_REQUEST)

        # Get user
        try:
            user = Driver.objects.get(id=user_id)
        except Driver.DoesNotExist:
            return Response({'msg': 'Driver does not exist', 'status': 'error'}, status=status.HTTP_400_BAD_REQUEST)

        # Check existing attendance
        existing_attendance = DriverAttendance.objects.filter(user=user, date=current_date).first()
        if existing_attendance:
            if existing_attendance.in_time:
                prev_time = datetime.strptime(existing_attendance.in_time, "%I:%M:%S %p").time()
                curr_time = datetime.strptime(current_time, "%I:%M:%S %p").time()

                if curr_time < prev_time:
                    return Response({
                        'msg': f'Invalid time! You cannot enter a time before the previous recorded time ({existing_attendance.in_time}).',
                        'status': 'error'
                    }, status=status.HTTP_400_BAD_REQUEST)

            return Response({'msg': 'Attendance already recorded', 'status': 'error'}, status=status.HTTP_400_BAD_REQUEST)

        # Check if profile photo exists
        if not user.profile_photo:
            return Response({'msg': 'No profile photo found for this user', 'status': 'error'}, status=status.HTTP_400_BAD_REQUEST)

        profile_photo_file = user.profile_photo  # stored on S3

        try:
            # Load and convert images
            uploaded_image = Image.open(photo).convert('RGB')
            uploaded_image = np.array(uploaded_image)

            profile_image = read_image_cv2(profile_photo_file)
            profile_image = cv2.cvtColor(profile_image, cv2.COLOR_BGR2RGB)

            # Face encoding
            profile_encoding = detect_and_encode_face(profile_image)
            uploaded_encoding = detect_and_encode_face(uploaded_image)

            if profile_encoding is None or uploaded_encoding is None:
                return Response({'msg': 'No face detected in one or both images', 'status': 'error'}, status=status.HTTP_400_BAD_REQUEST)

            # Face match
            is_match = compare_faces(profile_encoding, uploaded_encoding, tolerance=0.5)
            if not is_match:
                return Response({'msg': 'Face does not match. Please try again.', 'status': 'error'}, status=status.HTTP_400_BAD_REQUEST)

            location = request.data.get('location')  # ✅ Add this line
            # Save attendance
            attendance_data = {
                'user': user.id,
                'date': current_date,
                'in_time': current_time,
                'location': location,
            }

            serializer = DriverAttendanceSerializer(data=attendance_data)
            if serializer.is_valid():
                attendance = serializer.save()
                attendance.photo = photo
                attendance.save()
                return Response({'msg': 'Attendance recorded successfully', 'status': 'success', 'data': serializer.data}, status=status.HTTP_201_CREATED)
            else:
                return Response({'msg': 'Invalid data', 'status': 'error', 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

        except Exception as e:
            return Response({'msg': 'Error processing image', 'error': safe_error(e), 'status': 'error'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        

class AttendanceUpdateView(APIView):
    parser_classes = (MultiPartParser, FormParser)

    def post(self, request, *args, **kwargs):
        user_id = own_profile_id(request, 'DRIVER') or request.data.get('user')  # batch 2: driver = self
        date = request.data.get('date')
        out_photo = request.FILES.get('out_photo')
        out_time_str = request.data.get('out_time')  # Extract out_time in 12-hour format

        # Ensure user_id and out_photo are provided
        if not user_id or not out_photo:
            return Response({'msg': 'User ID and out_photo are required', 'status': 'error'}, status=status.HTTP_400_BAD_REQUEST)

        # Convert date string to datetime format
        try:
            provided_date = datetime.strptime(date, '%Y-%m-%d').date()
        except ValueError:
            return Response({'msg': 'Invalid date format', 'status': 'error'}, status=status.HTTP_400_BAD_REQUEST)

        current_date = now_ist().date()

        # Ensure attendance can only be marked for today
        if provided_date != current_date:
            return Response({'msg': f'Please set today\'s date: {current_date.strftime("%d-%m-%Y")}'}, status=status.HTTP_400_BAD_REQUEST)

        # Ensure out_time is not in the future
        # if out_time_str:
        #     try:
        #         # Convert provided date and time into a full datetime object
        #         out_datetime = datetime.strptime(f"{date} {out_time_str}", "%Y-%m-%d %I:%M:%S %p")
        #         current_datetime = datetime.now()

        #         if out_datetime > current_datetime:
        #             return Response({'Out time cannot be in the future'}, status=status.HTTP_400_BAD_REQUEST)

        #     except ValueError:
        #         return Response({'msg': 'Invalid time format. Use HH:MM:SS AM/PM.', 'status': 'error'}, status=status.HTTP_400_BAD_REQUEST)

        # Check if employee exists
        try:
            user = Driver.objects.get(id=user_id)
        except Driver.DoesNotExist:
            return Response({'msg': 'Employee does not exist', 'status': 'error'}, status=status.HTTP_400_BAD_REQUEST)

        # Check if attendance record exists for today for the given user
        attendance = DriverAttendance.objects.filter(user=user, date=current_date).first()

        if attendance and attendance.out_time:
            return Response({'msg': 'Attendance already marked for today'}, status=status.HTTP_400_BAD_REQUEST)

        # Check if user has a profile photo
        if not user.profile_photo:
            return Response({'msg': 'No profile photo found for this user', 'status': 'error'}, status=status.HTTP_400_BAD_REQUEST)
        
        profile_photo_file = user.profile_photo  # stored on S3

        try:
            # Convert uploaded photo and profile photo to arrays
            uploaded_image = Image.open(out_photo).convert('RGB')
            uploaded_image = np.array(uploaded_image)

            profile_image = read_image_cv2(profile_photo_file)
            profile_image = cv2.cvtColor(profile_image, cv2.COLOR_BGR2RGB)

            # Encode faces for comparison
            profile_encoding = detect_and_encode_face(profile_image)
            uploaded_encoding = detect_and_encode_face(uploaded_image)

            if profile_encoding is None or uploaded_encoding is None:
                return Response({'msg': 'No face detected in one or both images', 'status': 'error'}, status=status.HTTP_400_BAD_REQUEST)

            # Compare faces
            is_match = compare_faces(profile_encoding, uploaded_encoding, tolerance=0.5)

            if not is_match:
                return Response({'msg': 'Face does not match. Please try again.', 'status': 'error'}, status=status.HTTP_400_BAD_REQUEST)

            # Create new attendance record or update existing record
            data = request.data.copy()
            data.pop('out_photo', None)
            data['user'] = user.id

            # If no attendance record exists, create a new one
            if not attendance:
                serializer = DriverAttendanceSerializer(data=data)
            else:
                serializer = DriverAttendanceSerializer(attendance, data=data, partial=True)

            if serializer.is_valid():
                saved_attendance = serializer.save()
                saved_attendance.out_photo = out_photo
                saved_attendance.save()
                return Response({'msg': 'Attendance updated successfully', 'status': 'success', 'data': serializer.data}, status=status.HTTP_200_OK)
            else:
                return Response({'msg': 'Invalid data', 'status': 'error', 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

        except Exception as e:
            return Response({'msg': 'Error processing image', 'error': safe_error(e), 'status': 'error'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class AttendanceRetrieveView(APIView):


    def post(self, request, *args, **kwargs):

        data = request.data  # JSON data
        user_id = data.get('user')
        month_str = data.get('month')  # Format: "YYYY-MM"

        if not user_id:
            return Response({"msg": "User ID is required", "status": "error"}, status=status.HTTP_400_BAD_REQUEST)

        if not month_str:
            return Response({"msg": "Month is required (format: YYYY-MM)", "status": "error"}, status=status.HTTP_400_BAD_REQUEST)

        # Extract year and month from input
        try:
            year, month = map(int, month_str.split('-'))
        except ValueError:
            return Response({"msg": "Invalid month format. Use 'YYYY-MM'", "status": "error"}, status=status.HTTP_400_BAD_REQUEST)

        # Check if teacher exists
        try:
            user = Driver.objects.get(id=user_id)
        except Driver.DoesNotExist:
            return Response({"msg": "User does not exist", "status": "error"}, status=status.HTTP_404_NOT_FOUND)

        # Retrieve attendance records for the given month
        attendance_records = DriverAttendance.objects.filter(
            user=user, date__year=year, date__month=month
        ).order_by('date')

        if not attendance_records.exists():
            return Response({"msg": "No attendance records found for this month", "status": "success", "data": []}, status=status.HTTP_200_OK)

        serializer = DriverAttendanceSerializer(attendance_records, many=True, context={'request': request})

        return Response({"msg": "Attendance records retrieved", "status": "success", "data": serializer.data}, status=status.HTTP_200_OK)


class AttendanceRetrivebydateView(APIView):
    def post(self, request, *args, **kwargs):
        user_id = own_profile_id(request, 'DRIVER') or request.data.get('user')  # batch 2: driver = self
        attendance_date = request.data.get('date')

        if not user_id:
            return Response({
                'msg': 'User ID is required',
                'status': 'error'
            }, status=status.HTTP_400_BAD_REQUEST)

        if not attendance_date:
            return Response({
                'msg': 'Date is required',
                'status': 'error'
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            user = Driver.objects.get(id=user_id)
        except Driver.DoesNotExist:
            return Response({
                'msg': 'User does not exist',
                'status': 'error'
            }, status=status.HTTP_404_NOT_FOUND)

        try:
            attendance_record = DriverAttendance.objects.get(user=user, date=attendance_date)
        except DriverAttendance.DoesNotExist:
            return Response({
                'msg': 'No attendance record found for this user on the specified date',
                'status': 'success',
                'data': None
            }, status=status.HTTP_200_OK)

        serializer = DriverAttendanceSerializer(attendance_record, context={'request': request})

        return Response({
            'msg': 'Attendance record retrieved successfully',
            'status': 'success',
            'data': serializer.data
        }, status=status.HTTP_200_OK)
    


class DriverAttendanceFilterView(APIView): 
    def post(self, request, *args, **kwargs):
        try:
            # Extract filters from the request body
            filters = request.data.get("filters", {})
           

            if not isinstance(filters, dict):
                raise ValidationError("Filters must be a dictionary.")

            # Apply dynamic filters
            queryset = apply_filters(DriverAttendance, filters)
            debug_log("Result Count:", queryset.count())

            # Serialize the filtered data
            serializer = DriverAttendanceSerializer(queryset, many=True)
            return Response({"success": True, "data": serializer.data}, status=200)

        except Exception as e:
            return Response({"success": False, "error": safe_error(e)}, status=400)


# 
