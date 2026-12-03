"""The basic harness's model/tool loop: system prompt + every company tool + open_policy."""


class BasicLoop:
    """One episode of the basic harness: call the model, run its tool calls, repeat until it stops."""
    def __init__(self, complete):
        self.complete = complete

    def start(self, context):
        self.context = context
        self.messages = [{"role": "system", "content": context.prompt}]

    def respond(self, messages):
        self.messages.extend({"role": "user", "content": text} for text in messages)
        while True:
            reply = self.complete(self.messages, self.context.tools)
            self.context.emit_reply(reply.get("content", ""))
            calls = reply.get("tool_calls") or []
            if not calls:
                return False
            for call in calls:
                result = self.context.dispatch(call)
                self.messages.append({"role": "tool", "tool_call_id": call["id"],
                                      "content": result.content})
