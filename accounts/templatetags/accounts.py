from django import template

register = template.Library()

@register.filter
def get_field_errors(form, name):
    """Return the list of errors for field `name` in form, or []."""
    field = form.fields.get(name)
    if not field:
        return []
    errors = form.errors.get(name) if form.is_bound else None
    return errors or []