"""Integrate with your existing retriever and model generator."""
from client import PromptRegistryClient


def answer_question(question, retrieve, generate, registry: PromptRegistryClient):
    # retrieve() should perform document authorization BEFORE returning passages.
    # Pass it a function bound to the authenticated user's identity and tenant.
    docs = retrieve(question)
    context = "\n\n".join(docs)

    record = registry.get_prompt("hr_rag_prompt", alias="production")
    messages = registry.render(record, question=question, context=context)

    # Your model adapter translates these generic settings to provider parameters.
    answer = generate(messages=messages, model_settings=record["model_settings"])

    # Send this metadata to your tracing system, without sensitive input text.
    trace = {
        "prompt_name": record["name"],
        "prompt_version": record["version"],
        "prompt_hash": record["content_hash"],
        "prompt_cache_status": record["cache_status"],
        "model_id": record["model_settings"]["model_id"],
    }
    return answer, trace
