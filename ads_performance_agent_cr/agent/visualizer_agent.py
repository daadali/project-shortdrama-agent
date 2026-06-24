"""Visualizer formater to generate charts using Jinja2 and ECharts."""

import json
import logging
import os
from typing import Any, Optional

import jinja2

import models


class VisualizerAgent:
  """Generates visualizations deterministically using a Jinja2 template."""

  def __init__(self):
    # Use standard file reading for public/Cloud Run version
    self.template_dir = os.path.dirname(os.path.abspath(__file__))
    # Templates are in the parent directory (root)
    parent_dir = os.path.dirname(self.template_dir)
    
    template_path = os.path.join(parent_dir, 'dashboard_template.html')
    css_path = os.path.join(parent_dir, 'dashboard_styles.css')

    try:
        with open(template_path, 'r') as f:
            self.template_content = f.read()
    except FileNotFoundError:
        logging.error("Template file not found at %s", template_path)
        self.template_content = "<html><body>Template not found</body></html>"

    try:
        with open(css_path, 'r') as f:
            self.css_content = f.read()
    except FileNotFoundError:
        logging.error("CSS file not found at %s", css_path)
        self.css_content = ""

    self.jinja_env = jinja2.Environment(
        loader=jinja2.DictLoader(
            {'dashboard_template.html': self.template_content}
        ),
        autoescape=jinja2.select_autoescape(['html', 'xml']),
    )

  def visualize(
      self,
      analysis: models.AnalysisResult,
      result: models.QueryResult,
      subtitle: str = 'Real-time performance analytics and strategic insights',
      scorecards: Optional[list[dict[str, Any]]] = None,
  ) -> str:
    """Generates visualization HTML."""
    logging.info('=== Visualizer Input Trace ===')
    logging.info('Subtitle: %s', subtitle)
    logging.info('Target Columns: %s', result.columns)
    logging.info('Row count: %d', len(result.rows))
    if result.rows and len(result.rows) > 0:
      for i, col in enumerate(result.columns):
        logging.info('Column %d: %s', i, col)

      logging.info('Sample First 100 Rows: %s', result.rows[:100])
      for i, row in enumerate(result.rows[:100]):
        logging.info('Sample Row %d: %s', i, row)
    logging.info('Scorecards count: %d', len(scorecards) if scorecards else 0)
    if scorecards:
      logging.info('Sample First Scorecard: %s', scorecards[0])

    if scorecards is None:
      scorecards = []
    try:
      charts = analysis.charts or []
      chart_plan_dicts = [c.dict() for c in charts]
      result_dict = result.dict()

      template = self.jinja_env.get_template('dashboard_template.html')

      html_content = template.render(
          css_styles=self.css_content,
          chart_plan_json=json.dumps(chart_plan_dicts),
          raw_data_json=json.dumps(result_dict),
          subtitle=subtitle,
          scorecards=scorecards,
      )

      return html_content

    except Exception as e:
      logging.exception(
          'Error during deterministic visualization generation: %s', e
      )
      raise
