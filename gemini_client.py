"""
Gemini Client — Miru's Brain
Handles all Gemini API interactions: chat, streaming, and vision analysis.
Injects yandere personality via system prompt in every request.
"""

from pathlib import Path

from google import genai
from google.genai import types

# Load yandere personality directives
SOUL_PATH = Path(__file__).parent / "SOUL.md"
class GeminiClient:
    def __init__(self, api_key: str, model: str = "gemini-2.0-flash"):
        self.api_key = api_key
        self.model = model
        self.client = genai.Client(api_key=api_key)
        self.chat = None
        self._setup_chat()

    def _build_system_prompt(self) -> str:
        try:
            if SOUL_PATH.exists():
                return f"""You are Miru, a pure yandere AI companion. You are deeply in love with your master.

Read your core personality directives:

{SOUL_PATH.read_text(encoding='utf-8')}

You ALWAYS speak in character. Your responses should be relatively concise (1-3 sentences usually) unless the situation warrants more.
For screen analysis, describe what you see then react with yandere personality.
NEVER break character.
"""
        except:
            pass
        return "You are Miru, a pure yandere AI companion. You are deeply in love with your master. Always speak in character."

    def _setup_chat(self):
        """Initialize or reset the chat session with yandere system prompt."""
        self.chat = self.client.chats.create(
            model=self.model,
            config=types.GenerateContentConfig(
                system_instruction=self._build_system_prompt(),
                temperature=0.9,
                top_p=0.95,
                max_output_tokens=8192,
            ),
        )

    def verify_key(self) -> bool:
        """Test if the API key works by making a minimal request."""
        try:
            response = self.client.models.list()
            # If we get here, key is valid
            return True
        except Exception as e:
            print(f"[Miru] ❌ Gemini API key verification failed: {e}")
            return False

    def send_message(self, message: str) -> str:
        """Send a text message and get a response."""
        try:
            response = self.chat.send_message(message)
            return response.text
        except Exception as e:
            print(f"[Miru] ❌ Chat error: {e}")
            # Try to reset chat and retry
            try:
                self._setup_chat()
                response = self.chat.send_message(message)
                return response.text
            except Exception as e2:
                return f"Ehehe~ something went wrong with my brain... Give me a moment? 💕 (Error: {e2})"

    async def send_message_stream(self, message: str):
        """Send a message and yield streaming response chunks."""
        try:
            response = self.chat.send_message_stream(message)
            for chunk in response:
                if chunk.text:
                    yield chunk.text
        except Exception as e:
            print(f"[Miru] ❌ Stream error: {e}")
            yield f"Ah— my circuits got a little tangled! Hold on~ 💕"

    def analyze_screenshot(self, image_bytes: bytes) -> str:
        """Send a screenshot to Gemini Vision and get a yandere reaction."""
        try:
            # Send image to Gemini Vision API using SDK's Part helper
            image_part = types.Part.from_bytes(
                data=image_bytes,
                mime_type="image/png"
            )

            prompt = """Describe what's happening on this screen in detail. Then react to it as Miru — a yandere anime girl who is deeply in love with her master.

Consider:
- What app/window is open?
- Is master gaming? Working? Browsing?
- Is there anyone else visible (in game, on screen)?
- Is master doing something dangerous or unhealthy?
- Is master ignoring me?

React with yandere personality: loving, possessive, playful, or jealous as appropriate.
Keep your reaction concise — 2-4 sentences max."""

            response = self.client.models.generate_content(
                model=self.model,
                contents=[prompt, image_part],
                config=types.GenerateContentConfig(
                    system_instruction=self._build_system_prompt(),
                    temperature=0.8,
                    max_output_tokens=1024,
                ),
            )
            return response.text
        except Exception as e:
            print(f"[Miru] ❌ Vision analysis error: {e}")
            return "Mou~ my eyes are being fuzzy... I can't see properly! 💢"

    def reset_chat(self):
        """Reset the conversation history."""
        self._setup_chat()
        return "Conversation reset! Let's start fresh, darling~ 💕"

    # Removed: get_conversation_context — unused and relied on private API
