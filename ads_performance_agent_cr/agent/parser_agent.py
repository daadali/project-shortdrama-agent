"""Agent for parsing user questions into structured entities."""

import json
import logging
import re
import asyncio

from google.adk.agents import llm_agent
from google.adk.models import llm_request
from google.genai import types
from google.genai.errors import ServerError

import models
from tools import app_lookup_tool


class QuestionParser:
  """Parses a user question into a ParsedQuestion object."""

  def __init__(self, agent: llm_agent.Agent):
    self.agent = agent

  async def parse(
      self, question: str, tool_context: llm_agent.ToolContext = None
  ) -> models.ParsedQuestion:
    """Parses a user question into a ParsedQuestion object."""
    messages = [types.Content(role="user", parts=[types.Part(text=question)])]

    resolved_tools = await self.agent.canonical_tools(tool_context)
    tool_map = {tool.name: tool for tool in resolved_tools}
    tool_declarations = [tool._get_declaration() for tool in resolved_tools]

    response_text = ""

    for attempt in range(5):
      request = llm_request.LlmRequest(
          model=self.agent.canonical_model.model,
          contents=messages,
          config=types.GenerateContentConfig(
              system_instruction=self.agent.instruction,
              tools=[types.Tool(function_declarations=tool_declarations)]
              if tool_declarations
              else None,
              response_mime_type="application/json",
          ),
      )

      current_response_content = None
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
            if not response.partial and response.content:
              current_response_content = response.content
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
          logging.exception("Error during LLM content generation: %s", e)
          raise

      if not current_response_content:
        break

      messages.append(current_response_content)

      tool_calls = [
          p.function_call
          for p in current_response_content.parts
          if p.function_call
      ]

      if not tool_calls:
        response_text = "".join(
            [p.text for p in current_response_content.parts if p.text]
        )
        break

      tool_responses = []
      for tc in tool_calls:
        tool = tool_map.get(tc.name)
        if tool:
          logging.info(
              "Parser calling tool: %s with args: %s", tc.name, tc.args
          )
          try:
            res = await tool.run_async(args=tc.args, tool_context=tool_context)
            if not isinstance(res, str):
              res = json.dumps(res)
          except Exception as e:
            logging.exception("Error executing tool %s: %s", tc.name, e)
            res = f"Error: {str(e)}"

          tool_responses.append(
              types.Part.from_function_response(
                  name=tc.name, response={"result": res}
              )
          )
        else:
          tool_responses.append(
              types.Part.from_function_response(
                  name=tc.name,
                  response={"result": f"Error: Tool {tc.name} not found."},
              )
          )

      messages.append(types.Content(role="tool", parts=tool_responses))

    if not response_text:
      logging.error("LLM returned empty response for question: %s", question)
      return models.ParsedQuestion(original_question=question)

    try:
      data = json.loads(response_text)
      if isinstance(data, list) and data:
        if len(data) > 1:
          logging.warning(
              "LLM returned multiple matches. Treating as ambiguous."
          )
          ambiguous_matches = []
          for item in data:
            if isinstance(item, dict):
              match_val = item.get("app_id") or item.get("app_name")
              if match_val:
                ambiguous_matches.append(match_val)
          return models.ParsedQuestion(
              original_question=question,
              ambiguous_matches=ambiguous_matches
              if ambiguous_matches
              else None,
          )
        else:
          data = data[0]

      if not isinstance(data, dict):
        logging.error("LLM returned non-dictionary JSON: %s", response_text)
        return models.ParsedQuestion(original_question=question)

      return models.ParsedQuestion(
          app_id=data.get("app_id"),
          campaign_id=data.get("campaign_id"),
          app_name=data.get("app_name"),
          youtube_video_id=data.get("youtube_video_id"),
          date=data.get("year_month") or data.get("date"),
          country=data.get("country"),
          category=data.get("category"),
          ambiguous_matches=data.get("ambiguous_matches"),
          is_creative_insights_request=data.get(
              "is_creative_insights_request", False
          ),
          original_question=question,
      )
    except (json.JSONDecodeError, KeyError) as e:
      logging.error(
          "Failed to parse JSON response: %s. Error: %s", response_text, e
      )
      return models.ParsedQuestion(original_question=question)
