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

MAX_STEPS = 5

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

    #chain tool calling
    for step in range(MAX_STEPS):
        response = client.chat.completions.create(
                model=os.getenv("MODEL"),
                messages= messages,
                tools =TOOLS,
            )
        
        msg = response.choices[0].message

        if not msg.tool_calls:
            break

        messages.append(msg)

        for tool_call in msg.tool_calls:
            func_name = tool_call.function.name
            func_args = {}

            try:
                func_args = json.loads(tool_call.function.arguments or "{}")
                fun = FUNCTION_NAME_TO_FUNCTION_MAP[func_name]
                result = fun(**func_args)
            except Exception as e:
                result = f"Error while running {func_name}: {str(e)}"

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