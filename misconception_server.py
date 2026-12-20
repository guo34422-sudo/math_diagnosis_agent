"""本地 stdio MCP 服务器：只注册一个工具，复用已有搜索函数。"""
from mcp.server.fastmcp import FastMCP
from tool_diagnosis import search_misconceptions as local_search

server = FastMCP('misconceptions')


@server.tool()
def search_misconceptions(query: str) -> list[dict[str, str]]:
    """按中文错因关键词或标签检索本地错因库，无匹配返回空列表。"""
    return local_search(query)


if __name__ == '__main__':
    # stdout 专用于 MCP 协议；不要在服务器中 print 调试信息。
    server.run(transport='stdio')
