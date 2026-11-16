from langchain_core.messages import SystemMessage

from app.ai.llm import llm
from app.ai.agents.agent_prompt import SYSTEM_PROMPT
from app.ai.agents.state import TaskAgentState
from app.ai.tools.task_tools import TASK_TOOLS


# Bind the available tools to the model.
llm_with_tools = llm.bind_tools(TASK_TOOLS)


def agent_node(state: TaskAgentState) -> dict:
    """
    Ask the LLM whether to respond directly or call a tool.
    """

    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        *state["messages"],
    ]

    response = llm_with_tools.invoke(messages)

    return {
        "messages": [response]
    }