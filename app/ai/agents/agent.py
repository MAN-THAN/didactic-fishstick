from langgraph.graph import START, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from app.ai.agents.context import TaskAgentContext
from app.ai.agents.nodes import agent_node
from app.ai.agents.state import TaskAgentState
from app.ai.tools.task_tools import TASK_TOOLS
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import RetryPolicy  # Import the policy

# 1. Define your policy
my_retry_policy = RetryPolicy(
    max_attempts=3,
    initial_interval=1.0,
    retry_on=Exception  # Or specific exceptions like openai.RateLimitError
)

def build_task_agent():
    # Define the graph's state and runtime context.
    builder = StateGraph(
        state_schema=TaskAgentState,
        context_schema=TaskAgentContext,
    )

    # Register nodes.
    builder.add_node("agent", agent_node)
    builder.add_node("tools", ToolNode(TASK_TOOLS), retry_policy=my_retry_policy)  # Apply the policy

    # Start with the agent node.
    builder.add_edge(START, "agent")

    # If the LLM requested a tool, execute it.
    # Otherwise, finish the graph.
    builder.add_conditional_edges(
        "agent",
        tools_condition,
    )

    # After executing tools, return to the LLM.
    builder.add_edge("tools", "agent")

    return builder.compile(checkpointer=InMemorySaver())


# Build the graph once when the module loads.
task_agent = build_task_agent()