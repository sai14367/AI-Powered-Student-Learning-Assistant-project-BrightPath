"""Optional real-provider check: uses two Gemini calls and may use quota."""
import os
from pathlib import Path
from dotenv import load_dotenv
from ai_service import AIError, GeminiTutor

def main():
    load_dotenv(Path(__file__).resolve().parents[1] / ".env", override=False)
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key:
        raise SystemExit("Set GEMINI_API_KEY in your local .env first. Never commit the key.")
    tutor = GeminiTutor(key, os.getenv("GEMINI_MODEL", ""))
    try:
        for grade in (2, 8):
            answer = tutor.answer(grade, [], "Explain gravity.")
            print(f"\nGrade {grade}:\n{answer}")
        print(f"\nSuccessful live calls using {tutor.model}. Review the age appropriateness of both answers.")
    except AIError as error:
        raise SystemExit(f"Live AI test failed: {error}") from None

if __name__ == "__main__":
    main()
