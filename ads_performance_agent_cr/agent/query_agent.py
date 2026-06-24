import logging
import os
import asyncio
from google.adk.agents import llm_agent
from google.adk.models import llm_request
from google.genai import types
from google.genai.errors import ServerError
import models

TEMPLATES_DIR = os.path.join(os.path.dirname(__file__), "sql_templates")


def list_sql_templates() -> str:
  """Lists all available SQL templates."""
  try:
    files = [f for f in os.listdir(TEMPLATES_DIR) if f.endswith(".sql")]
    return "Available SQL templates: " + ", ".join(files)
  except Exception as e:
    return f"Error listing templates: {str(e)}"


def get_sql_template(template_name: str) -> str:
  """Returns the content of a specific SQL template.
  
  Args:
    template_name: The name of the template file (e.g., 'ranking.sql').
  """
  try:
    file_path = os.path.join(TEMPLATES_DIR, template_name)
    with open(file_path, "r") as f:
      return f.read()
  except Exception as e:
    return f"Error reading template '{template_name}': {str(e)}"


class QueryGenerator:
  """Generates F1 SQL queries based on a parsed question and provided schema."""

  def __init__(self, agent: llm_agent.Agent):
    self.agent = agent

  async def generate(
      self, parsed_q: models.ParsedQuestion, error_content: str = ""
  ) -> str:
    """Generates an F1 SQL query from a ParsedQuestion."""
    prompt = (
        f"Entities extracted: {parsed_q.model_dump_json()}\nOriginal question:"
        f" {parsed_q.original_question}"
    )
    if error_content:
      prompt += (
          f"\n\nPREVIOUS ATTEMPT FAILED with error: {error_content}\n"
          "Please fix the SQL query based on this error."
      )

    request = llm_request.LlmRequest(
        model=self.agent.canonical_model.model,
        contents=[types.Content(role="user", parts=[types.Part(text=prompt)])],
        config=types.GenerateContentConfig(
            system_instruction=self.agent.instruction
            if isinstance(self.agent.instruction, str)
            else None,
        ),
    )

    response_text = ""
    for attempt in range(3):
      try:
        async for response in self.agent.canonical_model.generate_content_async(
            request
        ):
          if response.error_message:
            logging.error(
                "LLM Error: %s (code: %s)",
                response.error_message,
                response.error_code,
            )
            raise RuntimeError(f"LLM call failed: {response.error_message}")

          if not response.partial:
            if response.content and response.content.parts:
              response_text = response.content.parts[0].text
        break # Success, break retry loop
      except ServerError as e:
        if "503" in str(e) or "high demand" in str(e):
          logging.warning(
              "Model busy (503), retrying in 1s... (Attempt %d/3)",
              attempt + 1,
          )
          await asyncio.sleep(1)
          if attempt == 2:
            raise
        else:
          raise
      except Exception as e:
        logging.exception("Error during LLM content generation for query: %s", e)
        raise

    if not response_text:
      logging.error(
          "Agent returned empty SQL response for question: %s",
          parsed_q.original_question,
      )
      raise RuntimeError("Agent returned empty SQL response")

    sql = response_text.strip()
    if sql.startswith("```sql"):
      sql = sql.split("```sql")[1].split("```")[0].strip()
    elif sql.startswith("```"):
      sql = sql.split("```")[1].split("```")[0].strip()

    return sql
