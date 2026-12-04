"""Expose legacy branding assets when present in the deployment."""

from django import template
from django.contrib.staticfiles import finders
from django.templatetags.static import static

register = template.Library()


@register.simple_tag
def optional_static(path):
    return static(path) if finders.find(path) else ""
