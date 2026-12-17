from uuid import uuid4

import pytest

from infra.saas_platform.context.tool_context import ToolContext
from infra.saas_platform.tool_market.dynamic_tool_builder import build_dynamic_tool

TEST_TOOL_CODE = """
def tool_func(a:int, b:int):
    return a+b
"""

TEST_PARAM_SCHEMA = {
    "type": "object",
    "properties": {
        "a": {"type": "integer"},
        "b": {"type": "integer"},
    },
    "required": ["a", "b"],
}


@pytest.mark.asyncio
async def test_dynamic_tool_builder():
    tool = await build_dynamic_tool(
        tool_name="func_to_plus",
        description="return the result",
        param_schema=TEST_PARAM_SCHEMA,
        run_code=TEST_TOOL_CODE,
        context=ToolContext(tenant_id=uuid4()),
    )
    result = await tool.ainvoke({"a": 30, "b": 20})

    assert result == 50
