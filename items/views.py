from school_attendance.utils import debug_log, now_ist, safe_error  # batch 5

from io import BytesIO
from django.forms import ValidationError
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from items.models import Item, ItemMonthlyStock, ItemUsage
from school_profile.models import schoolDetails
from school_profile.filters import apply_filters
from .serializers import ItemMonthlyStockSerializer, ItemSerializer


class ItemCreateView(APIView):
    def post(self, request, *args, **kwargs):
        name = request.data.get('name')

        # Check for duplicate item name (case-insensitive)
        if Item.objects.filter(name__iexact=name).exists():
            return Response({
                'msg': f'Item with name "{name}" already exists',
                'status': 'error'
            }, status=status.HTTP_400_BAD_REQUEST)

        serializer = ItemSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({
                'msg': 'Item added successfully',
                'status': 'success',
                'data': serializer.data
            }, status=status.HTTP_201_CREATED)

        return Response({
            'msg': 'Error in adding item',
            'status': 'error',
            'errors': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)


class ItemNameListView(APIView):
    def post(self, request, *args, **kwargs):
        debug_log("data",request.data)
        school_id = request.data.get("school_id")
        if not school_id:
                return Response({
                    "msg": "School ID is required.",
                    "status": "error",
                    "data": []
                }, status=status.HTTP_400_BAD_REQUEST)
        items = Item.objects.filter(school_id=school_id).values('id', 'name')
        return Response({
            'msg': 'Item names fetched successfully',
            'status': 'success',
            'data': list(items)
        }, status=status.HTTP_200_OK)


class ItemMonthlyStockCreateOrUpdateView(APIView):
    def post(self, request, *args, **kwargs):
        item_id = request.data.get('id')  
        month = request.data.get('month')
        year = request.data.get('year')
        quantity = request.data.get('quantity')

        if not all([item_id, month, year, quantity is not None]):
            return Response({
                'msg': 'All fields (id, month, year, quantity) are required',
                'status': 'error'
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            quantity = int(quantity)
        except ValueError:
            return Response({
                'msg': 'Quantity must be a valid integer',
                'status': 'error'
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            item = Item.objects.get(id=item_id)
        except Item.DoesNotExist:
            return Response({
                'msg': f'Item with id {item_id} not found',
                'status': 'error'
            }, status=status.HTTP_404_NOT_FOUND)

        try:
            stock, created = ItemMonthlyStock.objects.get_or_create(
                item=item,
                month=month,
                year=year,
                defaults={'quantity': quantity}
            )

            if not created:
                # Add to the existing quantity
                stock.quantity += quantity
                stock.save()
                return Response({
                    'msg': 'Monthly stock updated successfully',
                    'status': 'success',
                    'data': {
                        'id': item.id,
                        'month': stock.month,
                        'year': stock.year,
                        'quantity': stock.quantity
                    }
                }, status=status.HTTP_200_OK)

            return Response({
                'msg': 'Monthly stock added successfully',
                'status': 'success',
                'data': {
                    'id': item.id,
                    'month': stock.month,
                    'year': stock.year,
                    'quantity': stock.quantity
                }
            }, status=status.HTTP_201_CREATED)

        except Exception as e:
            return Response({
                'msg': 'Error while adding/updating monthly stock',
                'status': 'error',
                'errors': safe_error(e)
            }, status=status.HTTP_400_BAD_REQUEST)


class AllItemMonthlyStockView(APIView):
    def post(self, request, *args, **kwargs):
        month = request.data.get('month')
        year = request.data.get('year')

        if not all([month, year]):
            return Response({
                'msg': 'Both month and year are required',
                'status': 'error'
            }, status=status.HTTP_400_BAD_REQUEST)

        # Filter stocks by month and year
        stocks = ItemMonthlyStock.objects.select_related('item').filter(month=month, year=year)

        data = [
            {
                'item_id': stock.item.id,
                'item_name': stock.item.name,
                'month': stock.month,
                'year': stock.year,
                'quantity': stock.quantity
            }
            for stock in stocks
        ]

        return Response({
            'msg': 'Stock details fetched successfully',
            'status': 'success',
            'data': data
        }, status=status.HTTP_200_OK)

class ItemRetrieveView(APIView):
    def get(self, request, item_id, *args, **kwargs):
        try:
            item = Item.objects.get(id=item_id)
        except Item.DoesNotExist:
            return Response({
                'msg': 'Item not found',
                'status': 'error'
            }, status=status.HTTP_404_NOT_FOUND)

        serializer = ItemSerializer(item)
        return Response({
            'msg': 'Item retrieved successfully',
            'status': 'success',
            'data': serializer.data
        }, status=status.HTTP_200_OK)
    

class ItemRetrieveOrListView(APIView):
    def post(self, request, *args, **kwargs):
        item_id = request.data.get('id')
        month = request.data.get('month')  # optional
        year = request.data.get('year')    # optional

        # Case 1: If item ID is provided and also month+year
        if item_id and month and year:
            try:
                item = Item.objects.get(id=item_id)
                stock = ItemMonthlyStock.objects.filter(item=item, month=month, year=year).first()

                if not stock:
                    return Response({
                        'msg': f'No stock found for {month} {year}',
                        'status': 'error'
                    }, status=status.HTTP_404_NOT_FOUND)

                return Response({
                    'msg': f'Stock for {month} {year} retrieved successfully',
                    'status': 'success',
                    'data': {
                        'item_id': item.id,
                        'item_name': item.name,
                        'month': month,
                        'year': year,
                        'quantity': stock.quantity
                    }
                }, status=status.HTTP_200_OK)

            except Item.DoesNotExist:
                return Response({
                    'msg': 'Item not found',
                    'status': 'error'
                }, status=status.HTTP_404_NOT_FOUND)

        # Case 2: Only item ID (full item detail)
        elif item_id:
            try:
                item = Item.objects.get(id=item_id)
                serializer = ItemSerializer(item)
                return Response({
                    'msg': 'Item retrieved successfully',
                    'status': 'success',
                    'data': serializer.data
                }, status=status.HTTP_200_OK)
            except Item.DoesNotExist:
                return Response({
                    'msg': 'Item not found',
                    'status': 'error'
                }, status=status.HTTP_404_NOT_FOUND)

        # Case 3: No ID, return all items
        else:
            items = Item.objects.all()
            serializer = ItemSerializer(items, many=True)
            return Response({
                'msg': 'All items retrieved successfully',
                'status': 'success',
                'data': serializer.data
            }, status=status.HTTP_200_OK)

class ItemUpdateView(APIView):
    def post(self, request, *args, **kwargs):
        item_id = request.data.get('id')
        month = request.data.get('month')
        year = request.data.get('year')
        month_quantity = request.data.get('quantity')

        if not item_id:
            return Response({
                'msg': 'Item ID is required',
                'status': 'error'
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            item = Item.objects.get(id=item_id)
        except Item.DoesNotExist:
            return Response({
                'msg': 'Item not found',
                'status': 'error'
            }, status=status.HTTP_404_NOT_FOUND)

        serializer = ItemSerializer(item, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
        else:
            return Response({
                'msg': 'Error updating item',
                'status': 'error',
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)

        # Set default stock values
        stock_month = stock_year = stock_quantity = None

        if month and year and month_quantity is not None:
            try:
                month_quantity = float(month_quantity)
                stock, created = ItemMonthlyStock.objects.get_or_create(
                    item=item,
                    month=month,
                    year=year,
                    defaults={'quantity': month_quantity}
                )
                if not created:
                    stock.quantity = month_quantity
                    stock.save()

                stock_month = stock.month
                stock_year = stock.year
                stock_quantity = stock.quantity

            except Exception as e:
                return Response({
                    'msg': 'Error updating monthly quantity',
                    'status': 'error',
                    'detail': safe_error(e)
                }, status=status.HTTP_400_BAD_REQUEST)

        return Response({
            'msg': 'Item updated successfully',
            'status': 'success',
            'data': {
                'id': item.id,
                'name': item.name,
                'month': stock_month,
                'year': stock_year,
                'quantity': stock_quantity
            }
        }, status=status.HTTP_200_OK)

class AddMonthlyItemQuantityView(APIView):
    def post(self, request, *args, **kwargs):
        item_id = request.data.get('id')
        month = request.data.get('month')
        year = request.data.get('year')
        quantity = request.data.get('quantity')

        if not all([item_id, month, year, quantity]):
            return Response({
                'msg': 'All fields (id, month, year, quantity) are required',
                'status': 'error'
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            item = Item.objects.get(id=item_id)
        except Item.DoesNotExist:
            return Response({
                'msg': 'Item not found',
                'status': 'error'
            }, status=status.HTTP_404_NOT_FOUND)

        try:
            quantity = float(quantity)
        except ValueError:
            return Response({
                'msg': 'Quantity must be a number',
                'status': 'error'
            }, status=status.HTTP_400_BAD_REQUEST)

        # Update or create monthly stock
        stock, created = ItemMonthlyStock.objects.get_or_create(
            item=item, month=month, year=year,
            defaults={'quantity': quantity}
        )

        if not created:
            stock.quantity += quantity
            stock.save()

        # Also update total item quantity
        item.quantity += quantity
        item.save()

        return Response({
            'msg': f"Quantity added for {month} {year}",
            'status': 'success',
            'data': {
                'item_id': item.id,
                'item_name': item.name,
                'month': month,
                'year': year,
                'total_quantity': stock.quantity
            }
        }, status=status.HTTP_200_OK)

class UseItemView(APIView):
    def post(self, request, *args, **kwargs):
        item_id = request.data.get('id')
        used_quantity = request.data.get('quantity')
        unit = request.data.get('unit')
        used_date = request.data.get('used_date')  # Format: DD-MM-YYYY
        used_time = request.data.get('used_time')  # Format: HH:MM:SS AM/PM
        month = request.data.get('month')  # e.g., "Jan"
        year = request.data.get('year')    # e.g., 2025

        debug_log("data",request.data)
        if not all([item_id, used_quantity, unit, used_date, used_time, month, year]):
            return Response({'msg': 'All fields are required', 'status': 'error'}, status=400)

        try:
            item = Item.objects.get(id=item_id)
        except Item.DoesNotExist:
            return Response({'msg': 'Item not found', 'status': 'error'}, status=404)

        try:
            used_quantity = float(used_quantity)
        except ValueError:
            return Response({'msg': 'Quantity must be a number', 'status': 'error'}, status=400)

        if unit.lower() == 'g':
            used_quantity /= 1000

        try:
            stock = ItemMonthlyStock.objects.get(item=item, month=month, year=year)
        except ItemMonthlyStock.DoesNotExist:
            return Response({'msg': f'No stock found for {month} {year}', 'status': 'error'}, status=404)

        if used_quantity > stock.quantity:
            return Response({'msg': 'Not enough stock', 'status': 'error'}, status=400)

        stock.quantity -= used_quantity
        stock.save()

        ItemUsage.objects.create(
            item=item,
            quantity_used=used_quantity,
            date=used_date,
            time=used_time
        )

        return Response({
            'msg': 'Item used successfully',
            'status': 'success',
            'data': {
                'item_id': item.id,
                'item_name': item.name,
                'month': month,
                'year': year,
                'used_quantity': used_quantity,
                'remaining_quantity': stock.quantity,
                'used_date': used_date,
                'used_time': used_time
            }
        }, status=200)


class AddWasteStockView(APIView):
    def post(self, request, *args, **kwargs):
        item_id = request.data.get('id')
        quantity = request.data.get('quantity')
        unit = request.data.get('unit')
        month = request.data.get('month')
        year = request.data.get('year')

        if not all([item_id, quantity, unit, month, year]):
            return Response({'msg': 'All fields are required', 'status': 'error'}, status=400)

        try:
            item = Item.objects.get(id=item_id)
        except Item.DoesNotExist:
            return Response({'msg': 'Item not found', 'status': 'error'}, status=404)

        try:
            quantity = float(quantity)
        except ValueError:
            return Response({'msg': 'Quantity must be a number', 'status': 'error'}, status=400)

        if unit.lower() == 'g':
            quantity /= 1000  # convert grams to kg

        # Get main stock
        try:
            main_stock = ItemMonthlyStock.objects.get(item=item, month=month, year=year)
        except ItemMonthlyStock.DoesNotExist:
            return Response({'msg': f'No main stock found for {month} {year}', 'status': 'error'}, status=404)

        if quantity > main_stock.quantity:
            return Response({'msg': 'Not enough stock to mark as waste', 'status': 'error'}, status=400)

        # Subtract from main stock
        main_stock.quantity -= quantity
        main_stock.save()

        # Get or create waste stock
        waste_stock, created = ItemWasteMonthlyStock.objects.get_or_create(
            item=item, month=month, year=year,
            defaults={'quantity': quantity}
        )
        if not created:
            waste_stock.quantity += quantity
            waste_stock.save()

        return Response({
            'msg': 'Waste stock added and main stock updated',
            'status': 'success',
            'data': {
                'item_id': item.id,
                'item_name': item.name,
                'month': month,
                'year': year,
                'waste_added': quantity,
                'remaining_main_stock': main_stock.quantity,
                'total_waste_stock': waste_stock.quantity
            }
        }, status=200)
    
class GetTodayItemUsageView(APIView):
    def post(self, request, *args, **kwargs):
        today = now_ist().strftime("%d-%m-%Y")  # Assuming the date is stored in "DD-MM-YYYY" format
        usages = ItemUsage.objects.filter(date=today)

        if not usages.exists():
            return Response({'msg': 'No items used today', 'status': 'success', 'data': []}, status=200)

        data = []
        for usage in usages:
            data.append({
                'item_id': usage.item.id,
                'item_name': usage.item.name,
                'quantity_used': usage.quantity_used,
                'date': usage.date,
                'time': usage.time,
            })

        return Response({
            'msg': 'Items used today retrieved successfully',
            'status': 'success',
            'data': data
        }, status=200)
    

class GetMonthlyItemUsageView(APIView):
    def post(self, request, *args, **kwargs):
        month_str = request.data.get('month')  # Format: "YYYY-MM"

        if not month_str:
            return Response({'msg': 'Month is required in YYYY-MM format', 'status': 'error'}, status=400)

        try:
            parsed_date = datetime.strptime(month_str, "%Y-%m")
            target_month = parsed_date.month
            target_year = parsed_date.year
        except ValueError:
            return Response({'msg': 'Invalid month format. Use YYYY-MM.', 'status': 'error'}, status=400)

        usages = ItemUsage.objects.select_related('item').all()
        usage_summary = {}

        for usage in usages:
            try:
                usage_date = datetime.strptime(usage.date, "%d-%m-%Y")
                if usage_date.month == target_month and usage_date.year == target_year:
                    item_id = usage.item.id
                    if item_id not in usage_summary:
                        usage_summary[item_id] = {
                            'item_id': item_id,
                            'item_name': usage.item.name,
                            'total_used_kg': 0.0
                        }
                    usage_summary[item_id]['total_used_kg'] += usage.quantity_used
            except Exception as e:
                continue  # skip if date format is invalid

        data = [
            {
                'item_id': item['item_id'],
                'item_name': item['item_name'],
                'total_used_kg': round(item['total_used_kg'], 2)
            }
            for item in usage_summary.values()
        ]

        return Response({
            'msg': 'Monthly usage retrieved successfully',
            'status': 'success',
            'data': data
        }, status=200)
    


from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.http import HttpResponse
from django.template.loader import render_to_string
from weasyprint import HTML, CSS
import datetime
import os
from django.conf import settings
from .models import ItemMonthlyStock, ItemWasteMonthlyStock
from datetime import datetime
from .serializers import DayMenuSerializer
class AllItemMonthlyStockPdf(APIView):
    def post(self, request, *args, **kwargs):
        month_str = request.data.get('month')  # Format: "YYYY-MM"

        if not month_str:
            return Response({
                'msg': 'Month in format YYYY-MM is required.',
                'status': 'error'
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            parsed_date = datetime.strptime(month_str, "%Y-%m")
            month = parsed_date.strftime('%b')  # Example: "Apr"
            year = parsed_date.year
        except ValueError:
            return Response({
                'msg': 'Invalid month format. Use YYYY-MM (e.g., "2025-04").',
                'status': 'error'
            }, status=status.HTTP_400_BAD_REQUEST)

        # Fetch main and waste stock records
        main_stocks = ItemMonthlyStock.objects.select_related('item').filter(month=month, year=year)
        waste_stocks = ItemWasteMonthlyStock.objects.select_related('item').filter(month=month, year=year)

        waste_map = {w.item.id: w.quantity for w in waste_stocks}

        # Used quantity aggregation from ItemUsage model
        used_quantities = {}
        for usage in ItemUsage.objects.all():
            try:
                usage_date = datetime.strptime(usage.date, "%d-%m-%Y")
                if usage_date.month == parsed_date.month and usage_date.year == parsed_date.year:
                    used_quantities[usage.item_id] = used_quantities.get(usage.item_id, 0) + usage.quantity_used
            except Exception:
                continue

        if not main_stocks.exists() and not waste_stocks.exists() and not used_quantities:
            return Response({
                'msg': 'No stock or usage data found for the selected period.',
                'status': 'error'
            }, status=status.HTTP_404_NOT_FOUND)

        # Collect all item IDs involved
        all_item_ids = set([s.item.id for s in main_stocks] + list(waste_map.keys()) + list(used_quantities.keys()))

        stock_data = []
        for item_id in all_item_ids:
            item = Item.objects.get(id=item_id)
            main_stock = next((s for s in main_stocks if s.item.id == item_id), None)
            main_quantity = round(main_stock.quantity, 2) if main_stock else 0
            waste_quantity = round(waste_map.get(item_id, 0), 2)
            used_quantity = round(used_quantities.get(item_id, 0), 2)

            # Ensure balance quantity is never negative
            balance_quantity = max(round(main_quantity - waste_quantity - used_quantity, 2), 0)

            stock_data.append({
                'name': item.name,
                'main_quantity': main_quantity,
                'waste_quantity': waste_quantity,
                'used_quantity': used_quantity,
                'balance_quantity': balance_quantity,
                'month': month,
                'year': year
            })

        # Prepare context
        context = {
            'stocks': stock_data,
            'month': month,
            'year': year,
            'generated_date': now_ist().strftime('%d-%m-%Y'),
            'generated_time': now_ist().strftime('%I:%M %p'),
        }

        # Render HTML
        html_string = render_to_string('monthly_stock_report.html', context)

        # Path to Mangal font
        font_path = os.path.join(settings.BASE_DIR, 'static', 'fonts', 'mangal.ttf')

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
                text-align: center;
            }}
            th {{
                background-color: #f2f2f2;
            }}
        """)

        pdf = HTML(string=html_string).write_pdf(stylesheets=[css])

        response = HttpResponse(pdf, content_type='application/pdf')
        response['Content-Disposition'] = f'inline; filename=stock_report_{month}_{year}.pdf'
        return response



class ItemMonthlyFilterView(APIView): 
    def post(self, request, *args, **kwargs):
        try:
            # Extract filters from the request body
            filters = request.data.get("filters", {})
           

            if not isinstance(filters, dict):
                raise ValidationError("Filters must be a dictionary.")

            # Apply dynamic filters
            queryset = apply_filters(ItemMonthlyStock, filters)
            debug_log("Result Count:", queryset.count())

            # Serialize the filtered data
            serializer = ItemMonthlyStockSerializer(queryset, many=True)
            return Response({"success": True, "data": serializer.data}, status=200)

        except Exception as e:
            return Response({"success": False, "error": safe_error(e)}, status=400)





class ItemFilterView(APIView): 
    def post(self, request, *args, **kwargs):
        try:
            # Extract filters from the request body
            filters = request.data.get("filters", {})
           

            if not isinstance(filters, dict):
                raise ValidationError("Filters must be a dictionary.")

            # Apply dynamic filters
            queryset = apply_filters(Item, filters)
            debug_log("Result Count:", queryset.count())

            # Serialize the filtered data
            serializer = ItemSerializer(queryset, many=True)
            return Response({"success": True, "data": serializer.data}, status=200)

        except Exception as e:
            return Response({"success": False, "error": safe_error(e)}, status=400)


from .models import DayMenu

class DayMenuCreateAPIView(APIView):
    def post(self, request):
        school_id = request.data.get('school')
        debug_log("data",school_id)
        # school = get_object_or_404(schoolDetails, id=school_id)
        serializer = DayMenuSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({'msg': 'Day menu created successfully.', 'status': 'success', 'data': serializer.data}, status=201)
        return Response({'msg': 'Validation failed.', 'status': 'error', 'errors': serializer.errors}, status=400)


class DayMenuUpdateAPIView(APIView):
    def post(self, request):
        school_id = request.data.get('school')
        school = get_object_or_404(schoolDetails, id=school_id)
        if not school:
            return Response({'msg': 'Invalid school ID.', 'status': 'error'}, status=400)

        menu_id = request.data.get('id')
        if not menu_id:
            return Response({'msg': 'ID is required for update.', 'status': 'error'}, status=400)

        try:
            instance = DayMenu.objects.get(id=menu_id)
        except DayMenu.DoesNotExist:
            return Response({'msg': 'DayMenu not found.', 'status': 'error'}, status=404)

        serializer = DayMenuSerializer(instance, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response({'msg': 'Day menu updated successfully.', 'status': 'success', 'data': serializer.data})
        return Response({'msg': 'Validation failed.', 'status': 'error', 'errors': serializer.errors}, status=400)


class DayMenuRetrieveAPIView(APIView):
    def post(self, request):
        school_id = request.data.get('school')
        school = get_object_or_404(schoolDetails, id=school_id)
        if not school:
            return Response({'msg': 'Invalid school ID.', 'status': 'error'}, status=400)

        menu_id = request.data.get('id')
        if not menu_id:
            return Response({'msg': 'ID is required for retrieve.', 'status': 'error'}, status=400)

        try:
            instance = DayMenu.objects.get(id=menu_id)
            serializer = DayMenuSerializer(instance)
            return Response({'msg': 'Day menu retrieved.', 'status': 'success', 'data': serializer.data})
        except DayMenu.DoesNotExist:
            return Response({'msg': 'DayMenu not found.', 'status': 'error'}, status=404)


class DayMenuRetrieveAllAPIView(APIView):
    def post(self, request):
        school_id = request.data.get('school')
        debug_log("data",school_id)
        school = get_object_or_404(schoolDetails, id=school_id)
        if not school:
            return Response({'msg': 'Invalid school ID.', 'status': 'error'}, status=400)

        queryset = DayMenu.objects.all()  # Add filtering by school if DayMenu is related to School
        serializer = DayMenuSerializer(queryset, many=True)
        return Response({'msg': 'All day menus retrieved.', 'status': 'success', 'data': serializer.data})
