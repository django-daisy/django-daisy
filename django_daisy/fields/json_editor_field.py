from functools import lru_cache, wraps

from django import forms
from django.contrib.admin.options import BaseModelAdmin, InlineModelAdmin, ModelAdmin
from django.db import models


class JsonSourceEditorWidget(forms.Textarea):
    template_name = "fields/json_source_editor.html"

    def __init__(self, attrs=None):
        attrs = {
            "rows": 8,
            "dir": "ltr",
            "spellcheck": "false",
            **(attrs or {}),
        }
        attrs["class"] = f'{attrs.get("class", "")} font-mono'.strip()
        super().__init__(attrs)

    class Media:
        js = ("admin/fields/json-editor/json_source_editor.js",)


def _replace_json_textarea_widget(field):
    if isinstance(field, forms.JSONField) and type(field.widget) is forms.Textarea:
        widget = field.widget
        field.widget = JsonSourceEditorWidget(attrs=widget.attrs)
        field.widget.is_required = widget.is_required
        field.widget.is_localized = widget.is_localized


def _wrap_admin_form_class(form_class, base_form_class=None):
    if form_class is None or form_class is base_form_class:
        return form_class
    if getattr(form_class.__init__, "_daisy_json_source_editor", False):
        return form_class

    original_init = form_class.__init__

    @wraps(original_init)
    def init_with_json_editor(form, *args, **kwargs):
        original_init(form, *args, **kwargs)
        for field in form.fields.values():
            _replace_json_textarea_widget(field)

    init_with_json_editor._daisy_json_source_editor = True
    form_class.__init__ = init_with_json_editor
    return form_class


@lru_cache(maxsize=1)
def install_json_source_editor():
    """Enhance stock JSON textareas on Django admin forms."""
    original_formfield_for_dbfield = BaseModelAdmin.formfield_for_dbfield
    original_get_form = ModelAdmin.get_form
    original_get_changelist_form = ModelAdmin.get_changelist_form
    original_get_formset = InlineModelAdmin.get_formset

    @wraps(original_formfield_for_dbfield)
    def formfield_for_dbfield_with_json_editor(model_admin, db_field, request, **kwargs):
        formfield = original_formfield_for_dbfield(model_admin, db_field, request, **kwargs)
        if formfield is not None:
            _replace_json_textarea_widget(formfield)
        return formfield

    @wraps(original_get_form)
    def get_form_with_json_editor(model_admin, request, obj=None, change=False, **kwargs):
        form_class = original_get_form(model_admin, request, obj=obj, change=change, **kwargs)
        return _wrap_admin_form_class(form_class, getattr(model_admin, "form", None))

    @wraps(original_get_changelist_form)
    def get_changelist_form_with_json_editor(model_admin, request, **kwargs):
        form_class = original_get_changelist_form(model_admin, request, **kwargs)
        return _wrap_admin_form_class(form_class, getattr(model_admin, "form", None))

    @wraps(original_get_formset)
    def get_formset_with_json_editor(model_admin, request, obj=None, **kwargs):
        formset = original_get_formset(model_admin, request, obj=obj, **kwargs)
        _wrap_admin_form_class(formset.form, getattr(model_admin, "form", None))
        return formset

    BaseModelAdmin.formfield_for_dbfield = formfield_for_dbfield_with_json_editor
    ModelAdmin.get_form = get_form_with_json_editor
    ModelAdmin.get_changelist_form = get_changelist_form_with_json_editor
    InlineModelAdmin.get_formset = get_formset_with_json_editor


class JsonEditorWidget(forms.Textarea):
    template_name = 'fields/json_editor_field.html'
    schema_template = {}

    def get_context(self, name, value, attrs):
        context = super().get_context(name, value, attrs)
        context['schema_template'] = self.schema_template
        return context

    def __init__(self, attrs=None, schema_template=None):
        if schema_template:
            self.schema_template = schema_template

        super().__init__(attrs)

    class Media:
        js = [
            'admin/fields/json-editor/jsoneditor.min.js',
            'admin/fields/json-editor/json_editor_init.js'
        ]


class JsonEditorField(models.JSONField):
    schema = {}

    def __init__(self, *args, schema: dict, **kwargs):
        self.schema = schema
        super().__init__(*args, **kwargs)

    def formfield(self, **kwargs):
        kwargs.update({
            'widget': JsonEditorWidget(schema_template=self.schema),
        })
        return super(JsonEditorField, self).formfield(**kwargs)

    def deconstruct(self):
        name, path, args, kwargs = super().deconstruct()
        kwargs['schema'] = self.schema

        return name, path, args, kwargs
