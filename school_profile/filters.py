from django.core.exceptions import FieldError, ValidationError as DjangoValidationError
from rest_framework.exceptions import ValidationError


def apply_filters(model, filters):
    """Validate ORM lookups instead of silently dropping unknown filters."""
    if not isinstance(filters, dict):
        raise ValidationError("Filters must be a dictionary.")
    queryset = model.objects.all()
    # Validate each lookup independently, but apply the final filters together
    # to retain Django's existing multi-valued relationship semantics.
    for field, value in filters.items():
        if not isinstance(field, str) or not field or any(not part for part in field.split('__')):
            raise ValidationError("Invalid filter name.")
        try:
            queryset.filter(**{field: value})
        except (FieldError, ValueError, TypeError, DjangoValidationError):
            raise ValidationError(f"Invalid filter or value: {field[:100]}.")
    try:
        return queryset.filter(**filters)
    except (FieldError, ValueError, TypeError, DjangoValidationError):
        raise ValidationError("Invalid filter combination.")
