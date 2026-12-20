from __future__ import annotations

import re

from rest_framework.parsers import JSONParser
from rest_framework.renderers import JSONRenderer

CAMEL_BOUNDARY = re.compile(r"(?<!^)(?=[A-Z])")


def to_snake(value: str) -> str:
    return CAMEL_BOUNDARY.sub("_", value).lower()


def to_camel(value: str) -> str:
    head, *tail = value.split("_")
    return head + "".join(part[:1].upper() + part[1:] for part in tail)


def transform_keys(value, transform):
    if isinstance(value, dict):
        return {transform(str(key)): transform_keys(item, transform) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [transform_keys(item, transform) for item in value]
    return value


class CamelCaseJSONParser(JSONParser):
    def parse(self, stream, media_type=None, parser_context=None):
        data = super().parse(stream, media_type=media_type, parser_context=parser_context)
        return transform_keys(data, to_snake)


class CamelCaseJSONRenderer(JSONRenderer):
    def render(self, data, accepted_media_type=None, renderer_context=None):
        return super().render(
            transform_keys(data, to_camel),
            accepted_media_type=accepted_media_type,
            renderer_context=renderer_context,
        )
