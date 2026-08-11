from django import template

from crm.permissions import is_direttore as _is_direttore

register = template.Library()


@register.filter
def is_direttore(user):
    return _is_direttore(user)
