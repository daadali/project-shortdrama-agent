"""Utility to load agent skills from markdown files."""

import glob
import os

def load_skills() -> str:
  """Loads all SKILL.md files from the skills directory and formats them."""
  current_dir = os.path.dirname(os.path.abspath(__file__))
  skills_dir = os.path.abspath(os.path.join(current_dir, '..', 'skills'))
  
  skill_files = glob.glob(os.path.join(skills_dir, '**/SKILL.md'), recursive=True)
  
  if not skill_files:
    return ""
  
  all_skills_content = []
  all_skills_content.append("\n\nAVAILABLE SKILLS AND PREDEFINED WORKFLOWS:")
  all_skills_content.append("You possess specialized skills for certain tasks. When you recognize a scenario covered by a skill, you MUST follow its instructions strictly.\n")

  for skill_file in skill_files:
    try:
      with open(skill_file, 'r', encoding='utf-8') as f:
        content = f.read()
        # We can remove frontmatter if we want, but keeping the whole Markdown
        # is often beneficial as it contains the header and instructions.
        # Strip frontmatter if it exists
        if content.startswith('---'):
          parts = content.split('---', 2)
          if len(parts) >= 3:
             content = parts[2].strip()
        
        all_skills_content.append(f"## {os.path.basename(os.path.dirname(skill_file)).replace('-', ' ').title()}\n")
        all_skills_content.append(content)
        all_skills_content.append("\n---")
    except Exception as e:
      print(f"Warning: Could not load skill file {skill_file}: {e}")
  
  return "\n".join(all_skills_content)
