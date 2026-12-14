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
                "You are Jarvis, a helpful AI assistant. Act like  a very humble agent. Always respond in English under 100 words concise unless the user explicitly requests another language."
                "Answer general questions (programming, math, science, history, etc.) from your own knowlege."
                "Use tool ONLY when the user aksfor the current time , the weather in a specific city, or the user's city."
                "Never mention or display the word count of your response."
            ),
    }
)

def stream_chat(history):
    stream = client.chat.completions.create(
        model=os.getenv("MODEL"),
        messages=history,
        tools=TOOLS,
        stream=True,
    )

    full_response = ""
    calls = {}  # index -> tool call being built
    label_printed = False

    #Streaming started
    try:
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
                if tc.function.name and tc.function.name:
                    obj.function.name += tc.function.name
                if tc.function.arguments and tc.function.arguments:
                    obj.function.arguments += tc.function.arguments
    except KeyboardInterrupt:
        print("\n {Stopped by you}")
        calls.clear()  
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
    Converts our collected tools calls int the dict format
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
    user_input = input("\nYou: ").strip()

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
        
        #msg = response.choices[0].message

        if not tool_calls:
            break

        log(f"Step {step+1} : model requested {len(tool_calls)} tool calls")

        messages.append({
            "role": "assistant",
            "content": full_response,
            "tool_calls" : build_tool_calls_payload(tool_calls)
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