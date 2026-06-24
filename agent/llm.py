"""LLM configuration for the Document-to-Decision Assistant."""

import os

from dotenv import load_dotenv
from langchain_groq import ChatGroq

# Load API keys and model configuration from the .env file.
load_dotenv(override=True)


def get_llm():
    """Return the Groq chat model used by the assistant."""
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError("GROQ_API_KEY is missing from .env")

    return ChatGroq(
        model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
        api_key=api_key,
        temperature=0,
    )
