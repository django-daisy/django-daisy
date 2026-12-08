from django import forms
from django.contrib import admin
from django.contrib.admin.helpers import AdminReadonlyField
from django.contrib.auth.models import AnonymousUser
from django.db import models
from django.template import Context, Template
from django.test import RequestFactory, SimpleTestCase
from django.test.utils import isolate_apps

from django_daisy.fields.json_editor_field import (
    JsonEditorField,
    JsonEditorWidget,
    JsonSourceEditorWidget,
)
from django_daisy.fields.keyvalue_field import JsonKeyValueField, JsonKeyValueWidget


class CustomTextarea(forms.Textarea):
    pass


class PlainJsonForm(forms.Form):
    default = forms.JSONField()
    explicit = forms.JSONField(widget=forms.Textarea(attrs={"rows": 3}))
    daisy_widget = forms.JSONField(widget=JsonSourceEditorWidget)
    custom = forms.JSONField(widget=CustomTextarea)
    plain = forms.CharField(widget=forms.Textarea)


class JsonEditorTests(SimpleTestCase):
    def setUp(self):
        self.request = RequestFactory().get("/admin/")
        self.request.user = AnonymousUser()

    def test_ordinary_forms_keep_stock_textarea_outside_admin(self):
        form = PlainJsonForm()

        self.assertIs(type(form.fields["default"].widget), forms.Textarea)
        self.assertIs(type(form.fields["explicit"].widget), forms.Textarea)
        self.assertEqual(
            form.fields["default"].widget.template_name,
            "django/forms/widgets/textarea.html",
        )
        self.assertIsInstance(form.fields["daisy_widget"].widget, JsonSourceEditorWidget)
        self.assertIs(type(form.fields["custom"].widget), CustomTextarea)
        self.assertIs(type(form.fields["plain"].widget), forms.Textarea)

    @isolate_apps()
    def test_admin_model_and_custom_forms_use_json_source_editor(self):
        class Parent(models.Model):
            name = models.CharField(max_length=50)

            class Meta:
                app_label = "json_editor_tests"

        class Record(models.Model):
            parent = models.ForeignKey(Parent, on_delete=models.CASCADE, null=True)
            data = models.JSONField()
            kv_data = JsonKeyValueField()
            schema_data = JsonEditorField(schema={"type": "object"})
            notes = models.TextField()

            class Meta:
                app_label = "json_editor_tests"

        class CustomAdminForm(forms.ModelForm):
            extra_json = forms.JSONField(widget=forms.Textarea(attrs={"rows": 3}))
            custom_json = forms.JSONField(widget=CustomTextarea)

            class Meta:
                model = Record
                fields = ["data", "kv_data", "schema_data", "notes"]

        # Outside the admin, CustomAdminForm keeps stock Textarea.
        outside_form = CustomAdminForm()
        self.assertIs(type(outside_form.fields["data"].widget), forms.Textarea)
        self.assertIs(type(outside_form.fields["extra_json"].widget), forms.Textarea)

        site = admin.AdminSite()
        model_admin = admin.ModelAdmin(Record, site)
        admin_form_class = model_admin.get_form(self.request)
        admin_form = admin_form_class()
        self.assertIsInstance(admin_form.fields["data"].widget, JsonSourceEditorWidget)
        self.assertIsInstance(admin_form.fields["kv_data"].widget, JsonKeyValueWidget)
        self.assertIsInstance(admin_form.fields["schema_data"].widget, JsonEditorWidget)
        self.assertNotIsInstance(admin_form.fields["notes"].widget, JsonSourceEditorWidget)

        custom_model_admin = admin.ModelAdmin(Record, site)
        custom_model_admin.form = CustomAdminForm
        custom_admin_form = custom_model_admin.get_form(self.request)()
        self.assertIsInstance(custom_admin_form.fields["data"].widget, JsonSourceEditorWidget)
        self.assertIsInstance(custom_admin_form.fields["extra_json"].widget, JsonSourceEditorWidget)
        self.assertEqual(custom_admin_form.fields["extra_json"].widget.attrs["rows"], 3)
        self.assertIs(type(custom_admin_form.fields["custom_json"].widget), CustomTextarea)
        self.assertIs(type(CustomAdminForm.base_fields["extra_json"].widget), forms.Textarea)

        # Inline formsets and changelist forms also get JsonSourceEditorWidget.
        class RecordInline(admin.TabularInline):
            model = Record

        inline = RecordInline(Parent, site)
        inline_form = inline.get_formset(self.request)().forms[0]
        self.assertIsInstance(inline_form.fields["data"].widget, JsonSourceEditorWidget)

        changelist_form = model_admin.get_changelist_form(self.request)()
        self.assertIsInstance(changelist_form.fields["data"].widget, JsonSourceEditorWidget)

    @isolate_apps()
    def test_readonly_admin_json_uses_an_escaped_pretty_printed_preview(self):
        class Record(models.Model):
            data = models.JSONField()

            class Meta:
                app_label = "json_editor_tests"

        model_admin = admin.ModelAdmin(Record, admin.AdminSite())
        instance = Record(data={"number": 900719925474099312345, "text": "</pre>"})
        form = forms.modelform_factory(Record, fields=())(instance=instance)
        field = AdminReadonlyField(form, "data", is_first=True, model_admin=model_admin)

        template = Template("{% load dash_tags %}{% readonly_field_contents field %}")
        html = template.render(Context({"field": field}))

        self.assertIn("data-json-preview-value", html)
        self.assertIn('\n  &quot;number&quot;: 900719925474099312345', html)
        self.assertIn("&lt;/pre&gt;", html)
        self.assertNotIn("<textarea", html)
