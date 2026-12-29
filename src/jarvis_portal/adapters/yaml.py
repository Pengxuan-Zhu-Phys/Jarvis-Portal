"""YAML document IO for V2 calculators."""

from jarvis_portal.adapters._structured import read_yaml, replace_document, select
from jarvis_portal.core.schema import BuiltinSchema


class YamlAdapter(BuiltinSchema):
    format_name = "YAML"
    direction = "both"

    async def write_input(self, context, spec, data):
        if not spec.get("actions"):
            return {}
        return await context.run_blocking(replace_document, context, spec, data, is_yaml=True)

    async def read_output(self, context, spec):
        def read():
            payload = read_yaml(context.path(spec["path"]).read_text(encoding="utf-8"))
            return select(payload, spec.get("variables", []))

        return await context.run_blocking(read)
