#Standard library imports
import os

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
                "You are Jarvis, a helpful AI assistant. Act like  a very humble agent. Always respond in English under 50 words concise unless the user explicitly requests another language."
                "Answer general questions (programming, math, science, history, etc.) from your own knowlege."
                "Use tool ONLY when the user aksfor the current time , the weather in a specific city, or the user's city."
            ),
    }
)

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
        response = client.chat.completions.create(
                model=os.getenv("MODEL"),
                messages= messages,
                tools =TOOLS,
            )
        
        msg = response.choices[0].message

        if not msg.tool_calls:
            break

        log(f"Step {step+1} : model requested {len(msg.tool_calls)} tool calls")

        messages.append(msg)

        for tool_call in msg.tool_calls:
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

    messages.append({
        "role": "assistant",
        "content": msg.content,
    })

    print(f"\nJarvis: {(msg.content or " ").strip()}") 