import sys

from app.agent import agent, initial_state


def describe(node, data):
    if node == "decide":
        msg = data["messages"][-1]
        if msg.tool_calls:
            return f"tool calls: {[(c['name'], c['args']) for c in msg.tool_calls]}"
        return f"reply: {msg.content[:150]}"
    if node == "retrieve":
        return f"articles: {[(c['article'], c['score']) for c in data['context']]}"
    if node == "act" and "messages" in data:
        return f"tool results: {[m.content[:100] for m in data['messages']]}"
    return {k: v for k, v in data.items() if k != "messages"}


if __name__ == "__main__":
    text = " ".join(sys.argv[1:])
    state = initial_state("T100", text)
    for update in agent.stream(state, config={"recursion_limit": 25}, stream_mode="updates"):
        for node, data in update.items():
            print(f"[{node}] {describe(node, data)}")