"""Lightweight Pydantic v1 BaseModel compatibility fallback for Android."""

import sys
import types


class ValidationError(ValueError):
    def __init__(self, errors=None, model=None):
        self.errors_data = errors or []
        super().__init__(str(self.errors_data))

    def errors(self):
        return self.errors_data


class BaseModel:
    def __init__(self, **data):
        annotations = getattr(type(self), "__annotations__", {})
        for field_name, field_type in annotations.items():
            has_default = hasattr(type(self), field_name)
            default_val = getattr(type(self), field_name, None)
            if field_name in data and data[field_name] is not None:
                val = data[field_name]
            elif has_default:
                val = default_val
            else:
                val = None
            setattr(self, field_name, val)

        for k, v in data.items():
            if not hasattr(self, k):
                setattr(self, k, v)

    def dict(self, *args, **kwargs):
        annotations = getattr(type(self), "__annotations__", {})
        result = {}
        for k in annotations:
            result[k] = getattr(self, k, None)
        for k, v in self.__dict__.items():
            if not k.startswith("_") and k not in result:
                result[k] = v
        return result

    def model_dump(self, *args, **kwargs):
        return self.dict(*args, **kwargs)


def _ensure_submodules():
    subnames = [
        "pydantic.main",
        "pydantic.fields",
        "pydantic.types",
        "pydantic.error_wrappers",
        "pydantic.errors",
        "pydantic.utils",
        "pydantic.config",
        "pydantic.class_validators",
        "pydantic.networks",
    ]
    root_mod = sys.modules.get("pydantic")
    for sub in subnames:
        if sub not in sys.modules:
            m = types.ModuleType(sub)
            m.BaseModel = BaseModel
            m.ValidationError = ValidationError
            sys.modules[sub] = m
            if root_mod is not None:
                attr = sub.split(".", 1)[1]
                setattr(root_mod, attr, m)
