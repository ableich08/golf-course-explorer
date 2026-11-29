# Lab 3: Chatbot page
# TODO: Rename this file to fit your page. Keep the number at the front.
#
# A chatbot built with Pydantic AI (see the Pydantic AI pages on Canvas).
# It should:
#   - use a Pydantic AI Agent with instructions that fit your project's theme (no tools yet)
#   - use Streamlit's chat elements: st.chat_message and st.chat_input
#   - remember the conversation (message_history, saved in st.session_state)
#   - use try/except so an error shows a message instead of crashing the page
#   - stay on theme, without using any API or external data
#
# Your Gemini API key goes in .streamlit/secrets.toml as GOOGLE_API_KEY.


import os
import random
import time
import streamlit as st
from pydantic_ai import Agent
from pydantic_ai.models.fallback import FallbackModel
from pydantic_ai.models.google import GoogleModel
from pydantic_ai.providers.google import GoogleProvider

api_key = ""
if "GOOGLE_API_KEY" in st.secrets:
    api_key = st.secrets["GOOGLE_API_KEY"]
elif "GEMINI_API_KEY" in st.secrets:
    api_key = st.secrets["GEMINI_API_KEY"]

os.environ["GOOGLE_API_KEY"] = api_key

st.set_page_config(page_title="CaddieBot - Golf Assistant", page_icon="⛳")

col1, col2 = st.columns([4, 1], vertical_alignment="center")
with col1:
    st.title("⛳ CaddieBot: Your Golf Course Companion")
with col2:
    if st.button("Clear Chat", use_container_width=True):
        st.session_state.messages = [
            {
                "role": "assistant",
                "content": "Fresh scorecard! ⛳ How can I help with your golf game today?",
            }
        ]
        st.session_state.agent_history = []
        st.rerun()

st.caption("Ask me anything about golf rules, swing tips, club selection, or course etiquette!")

INSTRUCTIONS = (
    "You are CaddieBot, a friendly, encouraging, and knowledgeable golf caddie and course enthusiast. "
    "Keep your responses conversational, clear, and concise (around 2-4 sentences unless the user asks for a detailed explanation). "
    "RULES YOU MUST FOLLOW: "
    "1. Stay strictly on the theme of golf (rules, equipment, swing mechanics, golf history, course strategy, and etiquette). "
    "If the user asks about unrelated topics, politely steer the conversation back to golf. "
    "2. You DO NOT have access to any live golf course API, tee-time database, live weather, or external datasets. "
    "If a user asks you to look up specific real-time data (such as today's tee times, live green fees, exact course yardages from an API, or current tournament leaderboards), "
    "politely explain that you cannot look up live or external course data right now, and offer general golf advice instead."
)

@st.cache_resource
def get_golf_agent() -> Agent:
    provider = GoogleProvider(api_key=api_key)
    
    primary = GoogleModel("gemini-3.8-flash", provider=provider)
    fallback_1 = GoogleModel("gemini-3.5-flash-lite", provider=provider)
    fallback_2 = GoogleModel("gemini-3.6-flash", provider=provider)
    fallback_3 = GoogleModel("gemini-3.1-flash-lite", provider=provider)

    model_chain = FallbackModel(primary, fallback_1, fallback_2, fallback_3)
    return Agent(model_chain, instructions=INSTRUCTIONS)

def run_with_backoff(agent: Agent, prompt: str, history: list, max_retries: int = 3):
    """Retries transient 503/429 errors with exponential backoff and jitter."""
    for attempt in range(max_retries):
        try:
            return agent.run_sync(prompt, message_history=history)
        except Exception as err:
            err_str = str(err)
            is_transient = any(code in err_str for code in ("503", "UNAVAILABLE", "429"))
            if is_transient and attempt < max_retries - 1:
                delay = (2 ** (attempt + 1)) + random.uniform(0.2, 1.0)
                time.sleep(delay)
            else:
                raise

agent = get_golf_agent()

if "messages" not in st.session_state:
    st.session_state.messages = [
        {
            "role": "assistant",
            "content": "Welcome to the clubhouse! 🏌️‍♂️ I'm CaddieBot. Ask me about golf rules, club tips, or course strategy!",
        }
    ]

if "agent_history" not in st.session_state:
    st.session_state.agent_history = []

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

if prompt := st.chat_input("Ask CaddieBot a golf question..."):
    with st.chat_message("user"):
        st.markdown(prompt)
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("assistant"):
        with st.spinner("Reading the green..."):
            try:
                result = run_with_backoff(
                    agent,
                    prompt,
                    st.session_state.agent_history,
                )
                response_text = result.output

                st.markdown(response_text)
                st.session_state.messages.append(
                    {"role": "assistant", "content": response_text}
                )
                st.session_state.agent_history = result.all_messages()

            except Exception as e:
                error_msg = (
                    "Sorry, something went wrong while trying to reach the clubhouse. "
                    "Please try asking again in a moment! ⛳"
                )
                st.error(error_msg)
                print(f"Gemini Agent Error: {e}")
