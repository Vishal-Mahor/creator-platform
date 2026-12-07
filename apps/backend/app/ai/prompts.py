SCRIPT_SYSTEM = (
    "You write scripts for short vertical educational videos about software engineering. "
    "Be accurate. If you are not sure about a fact, leave it out instead of guessing. "
    "Write original wording; never copy text from documentation or articles. "
    "Reply with a single JSON object and nothing else."
)


def script_prompt(topic: str, duration_seconds: int, style: str, language: str, variation: int = 0) -> str:
    extra = f" This is rewrite number {variation}; use a different angle and different examples." if variation else ""
    return (
        f"Write a script for a {duration_seconds}-second video.\n"
        f"Topic: {topic}\nStyle: {style}\nLanguage: {language}\n\n"
        "Requirements:\n"
        "- hook: one short sentence that makes a developer want to keep watching.\n"
        "- body: 3 to 5 scenes. Each scene has the narration text and its duration in seconds. "
        f"The durations must add up to about {duration_seconds} seconds.\n"
        "- call_to_action: one short closing line.\n"
        "- Plain spoken language, no emojis, no hashtags."
        f"{extra}"
    )
