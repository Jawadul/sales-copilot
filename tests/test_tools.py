"""Tests for tool registry."""
from app.agents.tools import tool, get_tool, list_tools


def test_tool_registration():
    @tool(name="test_tool", description="A test tool")
    def my_tool(x: str, y: int) -> str:
        return f"{x}-{y}"

    assert "test_tool" in list_tools()
    td = get_tool("test_tool")
    assert td is not None
    assert td.name == "test_tool"
    schema = td.to_json_schema()
    assert schema["parameters"]["properties"]["x"]["type"] == "string"
    assert schema["parameters"]["properties"]["y"]["type"] == "integer"
    assert "x" in schema["parameters"]["required"]
