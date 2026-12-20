"""最小 MCP 客户端：启动本地子进程，初始化、列工具、调用后关闭。"""
import asyncio
import json
import sys
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def inspect_and_search(query):
    params = StdioServerParameters(command=sys.executable,
        args=['-B', str(Path(__file__).with_name('misconception_server.py').resolve())])
    async with asyncio.timeout(30):
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                listed = await session.list_tools()
                names = [tool.name for tool in listed.tools]
                if names != ['search_misconceptions']:
                    raise ValueError('MCP服务器工具列表与预期不符')
                result = await session.call_tool('search_misconceptions', {'query': query})
                if result.isError:
                    raise ValueError('MCP工具返回执行错误')
                structured = result.structuredContent
                if not isinstance(structured, dict) or not isinstance(structured.get('result'), list):
                    raise ValueError('MCP工具返回结构不合法')
                return {'tools': [t.model_dump(mode='json') for t in listed.tools],
                        'arguments': {'query': query}, 'entries': structured['result'],
                        'mcp_result': result.model_dump(mode='json')}


def search_via_mcp(query):
    # 当前 Agent 是同步终端程序，异步 MCP 会话在这一边界内完成。
    try:
        return asyncio.run(inspect_and_search(query))
    except Exception as exc:
        # SDK 子进程错误可能包装在 ExceptionGroup 内；统一成工具错误。
        raise ValueError(f'MCP调用失败：{type(exc).__name__}') from exc


if __name__ == '__main__':
    report = search_via_mcp('分配律漏乘')
    Path('logs').mkdir(exist_ok=True)
    Path('logs/mcp_standalone.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
