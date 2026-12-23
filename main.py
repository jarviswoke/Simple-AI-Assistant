# Standard library imports
import os
from types import SimpleNamespace

# Third-party imports
from openai import OpenAI
from dotenv import load_dotenv

# Local application imports
from tools import TOOLS, run_tool
from Utilities.utilities import log
from memory import list_chats, load_chat, save_chat, delete_chat


load_dotenv()

client = OpenAI(
    base_url=os.getenv("BASE_URL"),
    api_key=os.getenv("API_KEY")
)

MAX_STEPS = 5

SYSTEM_MESSAGES = {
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
    ),
}

messages = [SYSTEM_MESSAGES]
chat_file_path = None


def stream_chat(history):
    full_response = ""
    calls = {}  # index -> tool call being built
    label_printed = False
    stream = None

    # Streaming started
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

            # 1. Content Streaming
            if delta.content:
                if not label_printed:
                    print("\nJarvis: ", end="", flush=True)
                    label_printed = True

                print(delta.content, end="", flush=True)
                full_response += delta.content

            # 2. Tool Call
            for tc in (delta.tool_calls or []):
                obj = calls.setdefault(
                    tc.index,
                    SimpleNamespace(
                        id=None,
                        function=SimpleNamespace(
                            name="",
                            arguments=""
                        )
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
        calls.clear()

    finally:
        if stream is not None:
            stream.close()

    if label_printed:
        print()

    call_list = []

    for key in sorted(calls):
        call_list.append(calls[key])

    return full_response, call_list

def build_tool_calls_payload(tool_calls):
    """
    Converts collected tool calls into the dictionary format
    expected by the API.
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

# Print saved chats as a numbered list
def show_chats(chats):
    for chat_number, chat in enumerate(chats, start=1):
        title = chat["title"]
        count = chat["count"]
        updated = chat["updated"]

        print(
            f"{chat_number}. {title} - {count} messages "
            f"(Last updated: {updated})"
        )


# Offer to resume the last conversation
existing_chats = list_chats()

if existing_chats:
    last_chat = existing_chats[0]

    answer = input(
        f"Continue your last chat \"{last_chat['title']}\"? (y/n): "
    )

    if answer.strip().lower() == "y":
        data = load_chat(last_chat["path"])

        if data is not None:
            messages = [SYSTEM_MESSAGES] + data["messages"]
            chat_file_path = last_chat["path"]

            print(
                f"Resumed: {last_chat['title']} "
                f"({len(data['messages'])} messages)"
            )
        else:
            print("Could not load the last chat.")


# Chat loop starts here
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

    # Chat management commands
    command = user_input.lower()

    # Start a new chat
    if command == "/new":
        messages = [SYSTEM_MESSAGES]
        chat_file_path = None

        print("Started a new chat. The old one is still saved.")
        continue

    # Display saved chats
    elif command == "/chats":
        chats = list_chats()

        if chats:
            show_chats(chats)
        else:
            print("No saved chats yet.")

        continue

    # Resume a selected chat
    elif command == "/resume":
        chats = list_chats()

        if not chats:
            print("No chats to resume.")
            continue

        show_chats(chats)

        choice = input(
            "Chat number to resume (Press Enter to cancel): "
        ).strip()

        if not choice:
            print("Resume cancelled.")
            continue

        if not choice.isdigit() or not (1 <= int(choice) <= len(chats)):
            print("Invalid choice.")
            continue

        picked_chat = chats[int(choice) - 1]
        data = load_chat(picked_chat["path"])

        if data is None:
            print("That chat could not be loaded.")
            continue

        messages = [SYSTEM_MESSAGES] + data["messages"]
        chat_file_path = picked_chat["path"]

        print(
            f"Resumed: {picked_chat['title']} "
            f"({len(data['messages'])} messages)"
        )

        continue

    # Delete a selected chat
    elif command == "/delete":
        chats = list_chats()

        if not chats:
            print("No saved chats to delete.")
            continue

        show_chats(chats)

        choice = input(
            "Chat number to delete (Press Enter to cancel): "
        ).strip()

        if not choice:
            print("Delete cancelled.")
            continue

        if not choice.isdigit() or not (1 <= int(choice) <= len(chats)):
            print("Invalid choice.")
            continue

        picked_chat = chats[int(choice) - 1]

        confirm = input(
            f"Delete '{picked_chat['title']}' permanently? (y/n): "
        )

        if confirm.strip().lower() == "y":

            if delete_chat(picked_chat["path"]):
                print("Chat deleted successfully!")

                # Reset if the deleted chat was currently active
                if chat_file_path == picked_chat["path"]:
                    messages = [SYSTEM_MESSAGES]
                    chat_file_path = None

            else:
                print("Could not delete chat.")

        else:
            print("Delete cancelled.")

        continue

    # Add user message to conversation history
    messages.append({
        "role": "user",
        "content": user_input
    })

    # Chain tool calling
    for step in range(MAX_STEPS):

        full_response, tool_calls = stream_chat(messages)

        if not tool_calls:
            break

        log(
            f"Step {step + 1}: model requested "
            f"{len(tool_calls)} tool calls"
        )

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
        # Ran out of steps: model never gave the final answer
        fallback = "Sorry, I couldn't finish this within the step limit"

        messages.append({
            "role": "assistant",
            "content": fallback,
        })

        print(f"\nJarvis: {fallback}")

        chat_file_path = save_chat(chat_file_path, messages[1:])
        continue

    # Save final assistant response to conversation history
    messages.append({
        "role": "assistant",
        "content": full_response,
    })

    # Automatically save conversation
    chat_file_path = save_chat(chat_file_path, messages[1:])
