import os
from dotenv import load_dotenv
from agent.agent import Agent

load_dotenv()

agent = Agent()
print("SoccerAgent ready. Type 'quit' to exit.\n")

while True:
    user_input = input("You: ").strip()
    if not user_input or user_input.lower() == "quit":
        break
    reply = agent.chat(user_input)
    print(f"\nAgent: {reply}\n")
