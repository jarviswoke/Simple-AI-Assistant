from openai import OpenAI
from dotenv import load_dotenv
from tools import TOOLS, FUNCTION_NAME_TO_FUNCTION_MAP
import os
import json

load_dotenv()

client = OpenAI(
    base_url=os.getenv("BASE_URL"),
    api_key=os.getenv("API_KEY")
)

messages = []

messages.append(
    {
        "role": "system",
        "content": "You are Jarvis, a helpful AI assistant. Act like  a very humble agent. Always respond in English under 20 words unless the user explicitly requests another language."
    }
)

while True:
    user_input = input("\nYou: ")

    if user_input.lower() in ["exit", "quit", "bye", "goodbye"]:
        break

    messages.append(
        {
            "role": "user", 
            "content": user_input
            }
        )

    response = client.chat.completions.create(
        model=os.getenv("MODEL"),
        messages= messages,
        tools =TOOLS,
    )

    msg = response.choices[0].message
    if msg.tool_calls:
        messages.append(msg)

        for tool_call in msg.tool_calls:
            func_name = tool_call.function.name
            func_args = json.loads(tool_call.function.arguments or "{}")
            
            fun = FUNCTION_NAME_TO_FUNCTION_MAP[func_name]
            result = fun(**func_args)

            messages.append({
                "role": "tool",
                "name": tool_call.id,
                "content": str(result),
            })

        #2nd call to LLM API
        response = client.chat.completions.create(
            model=os.getenv("MODEL"),
            messages= messages,
        )

        msg = response.choices[0].message

    messages.append({
        "role": "assistant",
        "content": msg.content,
    })

    print(f"\nJarvis: {msg.content}") 