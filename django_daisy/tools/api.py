"""Tool registration, authorization, and the preview/commit contract."""
from dataclasses import dataclass, field
from typing import Callable, FrozenSet, Optional
import re

from django.core.exceptions import ImproperlyConfigured, PermissionDenied
from django.db import transaction
from django.http import HttpRequest


class ToolError(Exception):
    def __init__(self, code, message, details=None):
        super().__init__(message)
        self.code = code
        self.details = details

    def as_dict(self):
        error = {"code": self.code, "message": str(self)}
        if self.details is not None:
            error["details"] = self.details
        return error


@dataclass(frozen=True)
class ToolContext:
    site: object
    request: HttpRequest
    scopes: FrozenSet[str] = frozenset({"read"})
    excluded_models: FrozenSet[str] = frozenset()
    excluded_fields: dict = field(default_factory=dict)
    enabled_actions: FrozenSet[str] = frozenset()
    write_operations: Optional[FrozenSet[str]] = None
    open_upload: Optional[Callable] = None
    audit: Optional[Callable] = None

    @property
    def user(self):
        return self.request.user


@dataclass(frozen=True)
class WritePlan:
    """A validated preview and a callback that may write on the supplied database."""

    summary: dict
    state: object
    apply: Callable
    database: str = "default"


@dataclass(frozen=True)
class AdminTool:
    name: str
    description: str
    input_schema: dict
    handler: Callable
    permission: Callable
    writes: bool = False

    def descriptor(self):
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.input_schema,
        }


def object_schema(properties, required=()):
    return {
        "type": "object", "properties": properties,
        "required": list(required), "additionalProperties": False,
    }


def _validate_builtin_schema(schema, value):
    """Validate the schema vocabulary used by built-ins without an extra dependency."""
    types = {"object": dict, "array": list, "string": str, "integer": int, "boolean": bool}
    kind = schema.get("type")
    error = ToolError("invalid_input", "Tool arguments do not match the input schema.")
    if kind in types and (not isinstance(value, types[kind]) or (kind == "integer" and isinstance(value, bool))):
        raise error
    if "enum" in schema and value not in schema["enum"]:
        raise error
    if kind == "object":
        properties = schema.get("properties", {})
        if len(value) > schema.get("maxProperties", len(value)) or set(schema.get("required", ())) - value.keys():
            raise error
        additional = schema.get("additionalProperties", True)
        for name, item in value.items():
            child = properties.get(name, additional)
            if child is False:
                raise error
            if isinstance(child, dict):
                _validate_builtin_schema(child, item)
    elif kind == "array":
        if not schema.get("minItems", 0) <= len(value) <= schema.get("maxItems", len(value)):
            raise error
        for item in value:
            _validate_builtin_schema(schema.get("items", {}), item)
        if schema.get("uniqueItems") and any(item in value[:index] for index, item in enumerate(value)):
            raise error
    elif kind == "string":
        if not schema.get("minLength", 0) <= len(value) <= schema.get("maxLength", len(value)) or (
            "pattern" in schema and not re.search(schema["pattern"], value)
        ):
            raise error
    elif kind == "integer" and not schema.get("minimum", value) <= value <= schema.get("maximum", value):
        raise error


class ToolDispatcher:
    def __init__(self, projects=(), preview_store=None, schema_validator=None):
        from .admin import builtin_tools

        self.tools = {tool.name: tool for tool in builtin_tools()}
        for tool in projects:
            if not isinstance(tool, AdminTool):
                raise ImproperlyConfigured("Django Daisy project tools must be AdminTool instances.")
            if (
                not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", tool.name)
                or tool.name.startswith("admin_")
                or tool.name in self.tools
            ):
                raise ImproperlyConfigured("Invalid or duplicate Django Daisy project tool name.")
            if tool.input_schema.get("type") != "object":
                raise ImproperlyConfigured("Django Daisy tool inputs must use an object schema.")
            self.tools[tool.name] = tool
        self.preview_store = preview_store
        self.schema_validator = schema_validator
        if projects and schema_validator is None:
            raise ImproperlyConfigured("Project tools require a JSON Schema validator.")

    def _authorized(self, context, tool):
        user = context.user
        return (
            user.is_active and user.is_staff and context.site.has_permission(context.request)
            and "read" in context.scopes and tool.permission(context)
            and (not tool.writes or (
                "write" in context.scopes and self.preview_store is not None
                and (context.write_operations is None or tool.name in context.write_operations)
            ))
        )

    def catalog(self, context):
        descriptors = [
            tool.descriptor() for tool in self.tools.values()
            if not tool.writes and self._authorized(context, tool)
        ]
        writes = [tool for tool in self.tools.values() if tool.writes and self._authorized(context, tool)]
        if writes:
            operation = {"type": "string", "enum": [tool.name for tool in writes]}
            inputs = {"type": "object"}
            descriptors.extend([
                {
                    "name": "admin_preview_change",
                    "description": "Validate a write and get a short-lived preview. Use admin_describe_model for admin form inputs and admin_list_actions for action inputs.",
                    "input_schema": object_schema({"operation": operation, "inputs": inputs}, ("operation", "inputs")),
                },
                {
                    "name": "admin_commit_change",
                    "description": "Commit one preview with exactly the same operation and inputs.",
                    "input_schema": object_schema({
                        "operation": operation, "inputs": inputs, "preview_id": {"type": "string", "maxLength": 64},
                    }, ("operation", "inputs", "preview_id")),
                },
                {
                    "name": "admin_describe_write",
                    "description": "Get a write operation's input schema.",
                    "input_schema": object_schema({"operation": operation}, ("operation",)),
                },
            ])
        return descriptors

    def _validate(self, schema, arguments):
        if not isinstance(arguments, dict):
            raise ToolError("invalid_input", "Tool arguments must be an object.")
        if self.schema_validator:
            self.schema_validator(schema, arguments)
        else:
            _validate_builtin_schema(schema, arguments)

    def call(self, context, name, arguments):
        operations = {"admin_preview_change", "admin_commit_change", "admin_describe_write"}
        outcome = "failed"
        audit_name = "unknown_tool"
        try:
            if name not in operations:
                tool = self.tools.get(name)
                if tool is None or tool.writes or not self._authorized(context, tool):
                    raise ToolError("not_found", "Tool is unavailable.")
                audit_name = name
                self._validate(tool.input_schema, arguments)
                response = tool.handler(context, arguments)
            else:
                descriptor = next((item for item in self.catalog(context) if item["name"] == name), None)
                if descriptor is None:
                    raise ToolError("not_found", "Tool is unavailable.")
                audit_name = name
                self._validate(descriptor["input_schema"], arguments)
                operation = arguments["operation"]
                tool = self.tools.get(operation)
                if tool is None or not tool.writes or not self._authorized(context, tool):
                    raise ToolError("not_found", "Operation is unavailable.")
                if name == "admin_describe_write":
                    response = tool.descriptor()
                else:
                    action = "preview" if name == "admin_preview_change" else "commit"
                    audit_name = "%s:%s" % (action, tool.name)
                    response = self._write(context, name, tool, arguments)
            outcome = "ok"
            return response
        except PermissionDenied as exc:
            outcome = "forbidden"
            raise ToolError("forbidden", "Permission denied.") from exc
        except ToolError as exc:
            outcome = exc.code
            raise
        finally:
            if context.audit and name != "admin_describe_write":
                context.audit(audit_name, outcome)

    def _write(self, context, name, tool, arguments):
        inputs = arguments["inputs"]
        self._validate(tool.input_schema, inputs)
        if name == "admin_preview_change":
            plan = tool.handler(context, inputs)
            key = self.preview_store.create(tool.name, inputs, plan.state, plan.database)
            return {"preview_id": key, "changes": plan.summary}
        key = arguments["preview_id"]
        database = self.preview_store.claim(key, tool.name, inputs)
        try:
            with transaction.atomic(using=database):
                # Reload and lock the targets before comparing them to the preview.
                plan = tool.handler(context, inputs, lock=True)
                if plan.database != database:
                    raise ToolError("stale_preview", "The write database changed. Create a new preview.")
                self.preview_store.check_state(key, plan.state)
                response = plan.apply()
        except Exception:
            self.preview_store.finish(key, "failed")
            raise
        self.preview_store.finish(key, "committed")
        return response
