from langchain.agents import create_agent
from app.ai.llm import llm
from app.ai.agents.agent_prompt import SYSTEM_PROMPT
from app.ai.agents.context import TaskAgentContext
from app.ai.tools.task_tools import TASK_TOOLS

agent = create_agent(
        model=llm,
        tools=TASK_TOOLS,
        system_prompt=SYSTEM_PROMPT,
        context_schema=TaskAgentContext,
        name='task_agent'
)

