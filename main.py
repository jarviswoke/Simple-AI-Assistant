#Standard library imports
import os
from types import SimpleNamespace

#Third-party imports
from openai import OpenAI
from dotenv import load_dotenv

#Local application imports
from tools import TOOLS, run_tool
from Utilities.utilities import log

load_dotenv()

client = OpenAI(
    base_url=os.getenv("BASE_URL"),
    api_key=os.getenv("API_KEY")
)

messages = []

MAX_STEPS = 5

messages.append(
    {
        "role": "system",
        "content": (
            "You are Jarvis, a helpful AI assistant for Stark Technologies. "
            "Answer general questions (programming, science, advice) from your own knowledge. "
            "Use get_current_time, get_city_weather and get_user_city only for the current time, the weather or the user's city. "
            "For ANY question about Stark policies, benefits, leave, medical cover, HR, hiring, tech processes, incident reports or travel expenses, you MUST first call search_knowledge_base. "
            "Answer company questions ONLY from the text that search_knowledge_base returns. "
            "Do not use outside knowledge for company facts. "
            "After the answer, cite the source like (leave_policy.txt #3). "
            "If the returned text does not contain the answer, say exactly: "
            "I could not find this in the knowledge base. "
            "Keep answers under 100 words."
        )
    }
)

def stream_chat(history):
    full_response = ""
    calls = {}  # index -> tool call being built
    label_printed = False
    stream = None

    #Streaming started
    try:
        stream = client.chat.completions.create(
            model=os.getenv("MODEL"),
            messages=history,
            tools=TOOLS,
            stream=True,
        )

        for chunk in stream:
            if not chunk.choices:
                continue

            delta = chunk.choices[0].delta

            #1. Content Streaming: do we have messages(content) from the LLM
            if delta.content:
                if not label_printed:
                    print("\nJarvis: ", end="", flush=True)
                    label_printed = True
                print(delta.content, end="", flush=True)
                full_response += delta.content

            #2. Tool Call
            for tc in (delta.tool_calls or []):
                obj = calls.setdefault(
                    tc.index,
                    SimpleNamespace(
                        id=None,
                        function=SimpleNamespace(
                            name="",
                            arguments="")
                    ),
                )
                if tc.id:
                    obj.id = tc.id
                if tc.function and tc.function.name:
                    obj.function.name += tc.function.name
                if tc.function and tc.function.arguments:
                    obj.function.arguments += tc.function.arguments
    except KeyboardInterrupt:
        print("\n[Stopped by you]")
        calls.clear()  # drop half-built tool calls so incomplete arguments never run
    finally:
        if stream is not None:
            stream.close()

    if label_printed:
        print()  # Newline after the streamed response

    call_list = []
    for key in sorted(calls):
        call_list.append(calls[key])

    return full_response, call_list

def build_tool_calls_payload(tool_calls):
    """
    Converts our collected tool calls into the dict format
    that the API expects inside an assistant message.
    """

    payload = []

    for tool_call in tool_calls:
        tool_call_dict = {
            "id": tool_call.id,
            "type": "function",
            "function": {
                "name": tool_call.function.name,
                "arguments": tool_call.function.arguments,
            },
        }
        payload.append(tool_call_dict)
    return payload

#chat loop starts here
while True:
    try:
        user_input = input("\nYou: ").strip()
    except (KeyboardInterrupt, EOFError):
        print("\nGoodbye!")
        break

    if user_input.lower() in ["exit", "quit", "bye", "goodbye"]:
        break

    if not user_input:
        print("Please enter a valid input.")
        continue

    messages.append(
        {
            "role": "user",
            "content": user_input
        }
    )

    #chain tool calling
    for step in range(MAX_STEPS):
        full_response, tool_calls = stream_chat(messages)

        if not tool_calls:
            break

        log(f"Step {step+1} : model requested {len(tool_calls)} tool calls")

        messages.append({
            "role": "assistant",
            "content": full_response,
            "tool_calls": build_tool_calls_payload(tool_calls)
        })

        for tool_call in tool_calls:
            result = run_tool(tool_call)
            messages.append({
                "role": "tool",
                "tool_call_id": tool_call.id,
                "content": str(result),
            })

    else:
        #Ran out of steps: The model never gave the final answer
        fallback = "Sorry, I couldn't finish this within the step limit"
        messages.append({
            "role": "assistant",
            "content": fallback,
        })
        print(f"\nJarvis: {fallback}")
        continue

    #Final answer was already streamed to the screen, so just save it to history
    messages.append({
        "role": "assistant",
        "content": full_response,
    })