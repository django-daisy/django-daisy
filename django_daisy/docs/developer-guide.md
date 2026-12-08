# Django Daisy developer guide

Use this guide to configure Django Daisy in a Django project. The installed
package includes the guide for its own version. Check that version from
the project's Python environment:

```bash
python -c "from importlib.metadata import version; print(version('django-daisy'))"
```

## Installation

Install `django-daisy` and place `django_daisy` before `django.contrib.admin`
in `INSTALLED_APPS` so Daisy's admin templates take precedence. Include
`django.contrib.humanize` along with the standard Django admin dependencies.

```python
# settings.py
INSTALLED_APPS = [
    "django_daisy",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    # Keep your existing project apps here.
]
```

Keep the standard admin URL and model registrations. If the project uses a
custom admin site, see [Custom admin site](#custom-admin-site).

```python
# urls.py
from django.contrib import admin
from django.urls import path

urlpatterns = [
    path("admin/", admin.site.urls),
]
```

Run `python manage.py check` and open the admin. For deployments that serve
collected static assets, run `python manage.py collectstatic` as part of your
normal deployment.

## Branding, themes, and navigation

Merge these settings into your project's existing `DAISY_SETTINGS`
dictionary. Logo paths should resolve to assets served by your project.

```python
# settings.py
DAISY_SETTINGS = {
    "SITE_TITLE": "Shop admin",
    "SITE_HEADER": "Shop operations",
    "INDEX_TITLE": "Overview",
    "SITE_LOGO": "/static/shop/logo.svg",
    "SITE_LOGO_DARK": "/static/shop/logo-dark.svg",
    "DEFAULT_THEME": "light",
    "DEFAULT_THEME_DARK": "dark",
    "SHOW_THEME_SELECTOR": True,
    "APPS_REORDER": {
        "shop": {
            "icon": "fa-solid fa-store",
            "divider_title": "Operations",
            "priority": 10,
        },
    },
}
```

Set `THEME_LIST` to a list of `{"name": "Label", "value": "theme-id"}`
dictionaries to control the theme choices. Enable `LOAD_FULL_STYLES` when
using themes from the full DaisyUI stylesheet. `EXTRA_STYLES` and
`EXTRA_SCRIPTS` accept lists of additional asset paths.

For apps you own, you can also define `icon`, `divider_title`, and
`priority` on their `AppConfig`. Higher priorities appear first.
`APPS_REORDER` is keyed by app label and takes precedence over those
attributes. Set an entry's `hide` to `True` to hide it from the app list.
Use Django admin permissions to control direct access to its views.

For the language selector, define `LANGUAGES`, add Django's
`LocaleMiddleware` to `MIDDLEWARE` after `SessionMiddleware`, and include
`django.conf.urls.i18n` in the URLconf so Django can reverse `set_language`.

## Tabs on model forms

Add `"navtab"` to a fieldset's `classes` to display it as a tab. Use
`NavTabMixin` on an inline to put it in its own tab. The following example
assumes `Product` has `name` and `description` fields and
`ProductImage` has a foreign key to `Product`.

```python
# shop/admin.py
from django.contrib import admin
from django_daisy.mixins import NavTabMixin

from .models import Product, ProductImage


class ProductImageInline(NavTabMixin, admin.TabularInline):
    model = ProductImage
    extra = 0


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    fieldsets = (
        (None, {"fields": ("name",)}),
        ("Details", {"fields": ("description",), "classes": ("navtab",)}),
    )
    inlines = [ProductImageInline]
```

## Fields and widgets

Choose a model field for new models or when the project needs that field's
storage and form behavior. For existing fields, a compatible widget on a
`ModelForm` can change the admin UI without a schema change.

| Use case | Model field | Widget |
| --- | --- | --- |
| Schema-driven JSON editor | `django_daisy.fields.json_editor_field.JsonEditorField` with `schema={...}` | `JsonEditorWidget(schema_template=...)` from the same module |
| JSON object edited as key/value pairs | `django_daisy.fields.keyvalue_field.JsonKeyValueField` | `JsonKeyValueWidget` from the same module |
| Tags stored as comma-separated text in a 255-character field | `django_daisy.fields.tags_field.TagModelField` | `TagInputWidget` from the same module |
| Integer input with thousands separators | `django_daisy.fields.thousand_sep_field.ThousandSepField` | `ThousandSepWidget` from the same module |
| Character choices shown as radio buttons | `django_daisy.fields.checkbox.CheckBoxModelField` | Django's `forms.RadioSelect` |

With Daisy installed, a standard Django `JSONField` in the Django admin that
uses the stock `Textarea` gets Daisy's `JsonSourceEditorWidget` (from
`django_daisy.fields.json_editor_field`). Forms outside the admin keep
Django's default `Textarea` unless you explicitly use `JsonSourceEditorWidget`.
For an existing model `JSONField`, you can explicitly select a key/value editor
when the stored value is a JSON object:

```python
# shop/admin.py
from django import forms
from django.contrib import admin
from django_daisy.fields.keyvalue_field import JsonKeyValueWidget

from .models import Product


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ["name", "metadata"]
        widgets = {"metadata": JsonKeyValueWidget}


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    form = ProductForm
```

If `Product` already has an admin registration, assign the form on that
class. When rendering a Daisy widget in a custom template, include the
form's media so its JavaScript and CSS are loaded.

## Dashboard

Configure the admin index in `DAISY_SETTINGS["DASHBOARD"]`.

```python
# settings.py
DAISY_SETTINGS["DASHBOARD"] = {
    "activity_days": 14,
    "history_limit": 5,
    "show_user_chart": False,
}
```

Activity defaults to seven calendar days, including today, in the active
time zone. The range is 1–31 days. History defaults to ten entries.
Non-superuser staff see their own log entries. The user overview uses the
registered user admin's view/change permission and `get_queryset(request)`.
The registrations chart defaults to `date_joined` and can use another
concrete date field through `user_date_field`.

Use `show_stats`, `show_actions`, `show_activity`, `show_history`,
`show_user_stats`, and `show_user_chart` to control the corresponding
sections. Default quick actions link to up to six model add pages available
to the current user. Set `quick_actions` to a list of dictionaries with
`label`, `url`, and optional `icon`, or to `[]` to remove the links.
Custom destinations enforce their own permissions.

## Global admin search

Use `Ctrl+K` or `Cmd+K` to find accessible model pages and add actions.
Record search starts with an empty model allowlist. Enable it for specific
registered models that have `ModelAdmin.search_fields` or
`get_search_fields(request)` configured.

```python
# settings.py
DAISY_SETTINGS["GLOBAL_SEARCH"] = {
    "enabled": True,
    "models": ["shop.product"],
    "limit_per_model": 5,
}
```

Record search uses the active model admin's queryset, search results, and
object permissions. Apply tenant or row-level filtering in
`get_queryset(request)` and keep searchable fields appropriate for the
staff who can see them. Set `enabled` to `False` to disable global search.

## Custom admin site

Subclass `DaisyAdminSite` to retain Daisy's dashboard and search while
overriding project behavior. Point `DEFAULT_ADMIN_SITE_CLASS` at the
subclass and keep using `admin.site.urls` for the default admin.

```python
# shop/admin_site.py
from django_daisy.admin import DaisyAdminSite


class ShopAdminSite(DaisyAdminSite):
    def get_dashboard_config(self, request):
        config = super().get_dashboard_config(request)
        return {**config, "show_user_chart": request.user.is_superuser}
```

```python
# settings.py
DEFAULT_ADMIN_SITE_CLASS = "shop.admin_site.ShopAdminSite"
```

Other extension hooks include `get_dashboard_stats(request, defaults)`,
`get_dashboard_actions(request, defaults)`, `get_log_entries(request)`,
and `get_global_search_config(request)`. Dashboard stat dictionaries use
`label`, `value`, and optional `description` and `icon`. Action
dictionaries use `label`, `url`, and optional `icon`.

## Optional integrations

- [Django TinyMCE Editor](https://pypi.org/project/django-tinymce-editor/)
  adds rich-text editing.
- [Django Admin MCP](https://pypi.org/project/django-admin-mcp/) adds an
  optional admin chat and MCP transport.

For integrations in Python, Daisy's public `django_daisy.tools` module
exposes `AdminTool`, `ToolContext`, `ToolDispatcher`, and `WritePlan`.
Use the active admin site and authenticated Django request. For example,
to discover the read tools available to the current staff user:

```python
from django.contrib import admin
from django_daisy.tools import ToolContext, ToolDispatcher


def available_admin_tools(request):
    context = ToolContext(site=admin.site, request=request)
    return ToolDispatcher().catalog(context)
```
